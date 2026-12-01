"""表格本体构建上下文：不调用模型，不执行语义分类。"""
import json

import pyarrow as pa

from odge.ontology.semantic_asset import OntologyContext, SourceField
from odge.profiling.type_inference import infer_type


def sample_indices(total: int, limit: int = 20) -> tuple[int, ...]:
    """确定性等间隔抽样，覆盖首尾；不足 limit 时全部保留。"""
    if total < 0 or limit < 1:
        raise ValueError("Invalid sampling parameters")
    count = min(total, limit)
    if count <= 1:
        return tuple(range(count))
    return tuple(i * (total - 1) // (count - 1) for i in range(count))


def build_context(
    dataset_id: str, table: pa.Table, *, sample_limit: int = 20,
    max_cell_chars: int = 256,
) -> OntologyContext:
    """仅从已授权的本地快照抽样；原始表格不发生修改。"""
    if not 1 <= sample_limit <= 100 or max_cell_chars < 1:
        raise ValueError("Invalid context budget")
    if not table.num_columns:
        raise ValueError("Table has no fields")
    indices = sample_indices(table.num_rows, sample_limit)
    sample = table.take(pa.array(indices, type=pa.int64()))
    fields = []
    columns = []
    for ordinal, name in enumerate(table.column_names):
        values = sample.column(ordinal).to_pylist()
        kind, _ = infer_type(values)
        fields.append(SourceField(field_id=f"f{ordinal}", name=name,
                                  physical_type=kind))
        # 保留空值和字符串；截断仅影响模型上下文，不影响原始数据。
        columns.append([None if value is None else str(value)[:max_cell_chars]
                        for value in values])
    rows = tuple({field.field_id: value for field, value in zip(fields, row, strict=True)}
                 for row in zip(*columns, strict=True))
    return OntologyContext(dataset_id=dataset_id, fields=tuple(fields),
                           sample_rows=rows)


def compact_payload(context: OntologyContext, table_name: str,
                    *, max_chars: int = 60000) -> str:
    """数组按字段顺序排列，避免重复字段名；超预算明确拒绝而非丢字段。"""
    payload = json.dumps({
        "table_name": table_name,
        "fields": [f.model_dump(mode="json") for f in context.fields],
        "samples": [[row.get(f.field_id) for f in context.fields]
                    for row in context.sample_rows],
    }, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    if len(payload) > max_chars:
        raise ValueError("Context exceeds character budget; reduce sample size")
    return payload
