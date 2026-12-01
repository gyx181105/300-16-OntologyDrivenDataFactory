"""受限 DuckDB V2 执行器。失败行保留原始数据，禁止直接发布隔离区。"""
import logging

import pyarrow as pa
from odge.compiler.duckdb_compiler import quote_identifier
from odge.governance_ir.compiler_v2 import compile_dag
from odge.orchestrator.review_gate_v2 import require_approval
from .sandbox import isolated_connection
from .lineage import table_digest
from .models import ExecutionResult, RuleOutcome

log = logging.getLogger("odge.gir.executor")

def physical_type(t):
    if pa.types.is_string(t) or pa.types.is_large_string(t): return "string"
    if pa.types.is_integer(t): return "integer"
    if pa.types.is_decimal(t): return "decimal"
    if pa.types.is_date(t): return "date"
    if pa.types.is_timestamp(t): return "datetime"
    if pa.types.is_boolean(t): return "boolean"
    if pa.types.is_floating(t): return "float"
    raise ValueError("Unsupported Arrow type")

def execute_v2(dag, field_types, columns, table: pa.Table, *, trusted_approval,
               trusted_project_id, trusted_snapshot_id):
    log.info(
        "execute_v2 start project=%s snapshot=%s rows=%s nodes=%s cols=%s",
        trusted_project_id, trusted_snapshot_id, table.num_rows, len(dag.nodes), len(columns),
    )
    if (dag.project_id,dag.snapshot_id)!=(trusted_project_id,trusted_snapshot_id):
        log.error(
            "execution scope mismatch dag=(%s,%s) trusted=(%s,%s)",
            dag.project_id, dag.snapshot_id, trusted_project_id, trusted_snapshot_id,
        )
        raise ValueError("Execution scope mismatch")
    if table.num_rows > 100000 or table.nbytes > 128*1024**2 or len(dag.nodes)>1000:
        raise ValueError("Runtime budget exceeded")
    names = table.column_names
    if len({n.casefold() for n in names})!=len(names) or "__odge_row_id" in {n.casefold() for n in names}:
        raise ValueError("Invalid column names")
    if not set(columns.values()) <= set(names):
        missing = sorted(set(columns.values()) - set(names))
        log.error("unknown physical columns=%s", missing[:20])
        raise ValueError(f"Unknown physical column: {', '.join(missing[:5])}")
    for field,name in columns.items():
        actual = physical_type(table.schema.field(name).type)
        expected = field_types.get(field)
        if expected != actual:
            log.error(
                "input physical type mismatch field=%s column=%s expected=%s actual=%s",
                field, name, expected, actual,
            )
            raise ValueError(
                f"Input physical type mismatch: field={field} column={name} "
                f"expected={expected} actual={actual}"
            )
    digest = table_digest(table)
    if digest != dag.input_hash:
        log.error("input content mismatch dag_hash=%s table_hash=%s", dag.input_hash[:12], digest[:12])
        raise ValueError("Input content mismatch")
    approved_hash = require_approval(dag,field_types,columns,trusted_approval)
    compiled = compile_dag(dag,field_types)
    outcomes = []
    bad = set()
    targets = {"string":"VARCHAR","integer":"BIGINT","decimal":"DECIMAL(38,10)","date":"DATE"}
    with isolated_connection() as conn:
        conn.register("incoming",table.append_column("__odge_row_id",pa.array(range(table.num_rows),type=pa.int64())))
        conn.execute("CREATE TEMP TABLE work AS SELECT * FROM incoming")
        for node in compiled.nodes:
            op = node.operator
            col = quote_identifier(columns[op.field_id])
            phys = columns[op.field_id]
            failed = ()
            if op.kind == "NORMALIZE":
                fn = {"trim":"trim","lower":"lower","upper":"upper"}[op.mode]
                conn.execute(f"UPDATE work SET {col}={fn}({col})")
            elif op.kind == "MASK":
                conn.execute(f"UPDATE work SET {col}='[REDACTED]' WHERE {col} IS NOT NULL")
            elif op.kind == "CAST":
                target = targets[op.target]
                expr = f"TRY_CAST({col} AS {target})"
                # 整数转换拒绝小数及非整数字符串，避免静默舍入。
                if op.target == "integer":
                    expr = f"CASE WHEN regexp_full_match(CAST({col} AS VARCHAR), '[+-]?[0-9]+') THEN {expr} ELSE NULL END"
                failed = tuple(r[0] for r in conn.execute(f'SELECT "__odge_row_id" FROM work WHERE {col} IS NOT NULL AND ({expr}) IS NULL ORDER BY 1').fetchall())
                conn.execute(f"ALTER TABLE work ALTER COLUMN {col} TYPE {target} USING ({expr})")
            elif op.kind == "VALIDATE":
                predicate = f"{col} IS NULL"
                if op.check == "non_blank": predicate += f" OR trim({col})=''"
                failed = tuple(r[0] for r in conn.execute(f'SELECT "__odge_row_id" FROM work WHERE {predicate} ORDER BY 1').fetchall())
            elif op.kind == "UNIQUE":
                # 保留每组首次出现，后续重复行隔离
                distinct = conn.execute(
                    f'SELECT COUNT(DISTINCT {col}) FROM work WHERE {col} IS NOT NULL'
                ).fetchone()[0]
                failed = tuple(
                    r[0]
                    for r in conn.execute(
                        f'''
                        SELECT w."__odge_row_id"
                        FROM work w
                        WHERE w.{col} IS NOT NULL
                          AND EXISTS (
                            SELECT 1 FROM work earlier
                            WHERE earlier.{col} IS NOT DISTINCT FROM w.{col}
                              AND earlier."__odge_row_id" < w."__odge_row_id"
                          )
                        ORDER BY 1
                        '''
                    ).fetchall()
                )
                log.info(
                    "UNIQUE field=%s column=%s distinct=%s isolated=%s",
                    op.field_id, phys, distinct, len(failed),
                )
            elif op.kind == "ACCEPTED_VALUES":
                literals = ", ".join(
                    "'" + str(v).replace("'", "''") + "'" for v in op.values
                )
                failed = tuple(
                    r[0]
                    for r in conn.execute(
                        f'''
                        SELECT "__odge_row_id" FROM work
                        WHERE {col} IS NOT NULL
                          AND CAST({col} AS VARCHAR) NOT IN ({literals})
                        ORDER BY 1
                        '''
                    ).fetchall()
                )
            else:
                raise ValueError("Unsupported operator")
            if failed:
                log.info(
                    "op fail node=%s kind=%s field=%s column=%s failed_rows=%s",
                    node.node_id, op.kind, op.field_id, phys, len(failed),
                )
            bad.update(failed)
            outcomes.append(RuleOutcome(node.node_id,failed))
        projection = ", ".join(quote_identifier(n) for n in names)
        transformed = conn.execute(f'SELECT {projection} FROM work ORDER BY "__odge_row_id"').to_arrow_table()
    processed = transformed.take(pa.array([i for i in range(table.num_rows) if i not in bad],type=pa.int64()))
    quarantine = table.take(pa.array(sorted(bad),type=pa.int64()))
    log.info(
        "execute_v2 done passed=%s quarantined=%s ops=%s",
        processed.num_rows, quarantine.num_rows, len(outcomes),
    )
    return ExecutionResult(processed,quarantine,tuple(outcomes),approved_hash,digest,table_digest(processed))
