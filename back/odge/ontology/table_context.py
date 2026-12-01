"""表格本体构建上下文：字段级语义抽样 + 少量整行关系样本。"""
from __future__ import annotations

import json
import re
import pyarrow as pa

from odge.ontology.semantic_asset import OntologyContext, SourceField
from odge.profiling.type_inference import infer_type, is_missing

# 扫描上限：只为抽代表值，不把整表塞进模型。
_SCAN_ROWS = 2000
_ENUM_DISTINCT_MAX = 8
_LONG_TEXT_CHARS = 80
_ID_NAME = re.compile(
    r"(?:^|_)(id|sn|no|code|uuid|身份证|病案号|住院号|门诊号)(?:$|_)",
    re.IGNORECASE,
)
_NAME_PII = re.compile(r"(?:姓名|patient_name|^name$)", re.IGNORECASE)


def sample_indices(total: int, limit: int = 3) -> tuple[int, ...]:
    """确定性等间隔抽样，覆盖首尾；不足 limit 时全部保留。"""
    if total < 0 or limit < 1:
        raise ValueError("Invalid sampling parameters")
    count = min(total, limit)
    if count <= 1:
        return tuple(range(count))
    return tuple(i * (total - 1) // (count - 1) for i in range(count))


def _blank(value: object) -> bool:
    return is_missing(value)


def _as_text(value: object) -> str:
    return str(value).strip()


def _truncate(value: object, max_chars: int) -> str | int | float | bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, float):
        return value
    text = _as_text(value)
    return text if len(text) <= max_chars else text[:max_chars]


def _mask_identifier(value: object) -> str:
    text = _as_text(value)
    if len(text) <= 2:
        return "*" * len(text)
    return f"{text[0]}***{text[-1]}"


def _looks_identifier(name: str) -> bool:
    return bool(_ID_NAME.search(name) or _NAME_PII.search(name))


def _unique_non_null(values: list[object]) -> list[object]:
    out: list[object] = []
    seen_keys: set[object] = set()
    for value in values:
        if _blank(value):
            continue
        if isinstance(value, bool):
            key: object = ("bool", value)
        elif isinstance(value, int):
            key = ("int", value)
        elif isinstance(value, float):
            key = ("float", value)
        else:
            key = ("str", _as_text(value))
        if key in seen_keys:
            continue
        seen_keys.add(key)
        out.append(value)
    return out


def _pick_numeric(values: list[object], limit: int) -> list[object]:
    unique = _unique_non_null(values)
    if len(unique) <= limit:
        return unique
    try:
        ordered = sorted(unique, key=lambda item: float(item))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return unique[:limit]
    if limit == 1:
        return [ordered[len(ordered) // 2]]
    if limit == 2:
        return [ordered[0], ordered[-1]]
    # 低 / 分位 / 高，再按序补齐，始终保留两端。
    anchors = [ordered[0]]
    for index in range(1, limit - 1):
        anchors.append(ordered[index * (len(ordered) - 1) // (limit - 1)])
    anchors.append(ordered[-1])
    picks: list[object] = []
    for item in anchors:
        if item not in picks:
            picks.append(item)
    for item in ordered:
        if len(picks) >= limit:
            break
        if item not in picks:
            picks.append(item)
    return sorted(picks[:limit], key=lambda item: float(item))  # type: ignore[arg-type]


def _example_budget(kind: str, name: str, uniques: list[object]) -> tuple[int, int, bool]:
    """返回 (最多示例数, 截断字符数, 是否按标识脱敏)。"""
    if _looks_identifier(name):
        return 2, 64, True
    if kind == "boolean":
        return 2, 32, False
    if kind in {"date", "datetime"}:
        return 3, 32, False
    if kind in {"integer", "decimal"}:
        return 5, 32, False
    # 长文本：平均长度或任一超阈值
    lengths = [len(_as_text(v)) for v in uniques[:50]]
    avg = sum(lengths) / len(lengths) if lengths else 0
    if avg >= _LONG_TEXT_CHARS or (lengths and max(lengths) >= 128):
        return 1, 128, False
    if len(uniques) <= _ENUM_DISTINCT_MAX:
        return min(5, max(1, len(uniques))), 64, False
    return 5, 64, False


def sample_field_examples(
    values: list[object],
    *,
    name: str,
    physical_type: str,
) -> tuple[str | int | float | bool, ...]:
    """按字段类型抽取少量去重代表值；全空则返回空元组。"""
    uniques = _unique_non_null(values)
    if not uniques:
        return ()
    limit, max_chars, mask = _example_budget(physical_type, name, uniques)
    if physical_type in {"integer", "decimal"} and not mask:
        picked = _pick_numeric(uniques, limit)
    else:
        picked = uniques[:limit]
    examples: list[str | int | float | bool] = []
    for value in picked:
        if mask:
            examples.append(_mask_identifier(value))
        else:
            clipped = _truncate(value, max_chars)
            if isinstance(clipped, (str, int, float, bool)):
                examples.append(clipped)
    return tuple(examples)


def build_context(
    dataset_id: str,
    table: pa.Table,
    *,
    sample_limit: int = 3,
    max_cell_chars: int = 48,
    scan_rows: int = _SCAN_ROWS,
) -> OntologyContext:
    """字段级 examples + 少量整行关系样本；不修改原始快照。"""
    if not 1 <= sample_limit <= 20 or max_cell_chars < 1 or scan_rows < 1:
        raise ValueError("Invalid context budget")
    if not table.num_columns:
        raise ValueError("Table has no fields")

    scan_count = min(table.num_rows, scan_rows)
    scan = table.slice(0, scan_count) if scan_count else table.slice(0, 0)
    relation_indices = sample_indices(table.num_rows, sample_limit) if table.num_rows else ()
    relation = table.take(pa.array(relation_indices, type=pa.int64())) if relation_indices else table.slice(0, 0)

    fields: list[SourceField] = []
    relation_columns: list[list[object]] = []
    for ordinal, name in enumerate(table.column_names):
        scanned = scan.column(ordinal).to_pylist()
        kind, _ = infer_type(scanned)
        examples = sample_field_examples(scanned, name=name, physical_type=kind)
        fields.append(SourceField(
            field_id=f"f{ordinal}",
            name=name,
            physical_type=kind,
            examples=examples,
        ))
        rel_values = relation.column(ordinal).to_pylist() if relation_indices else []
        relation_columns.append([
            None if _blank(value) else _truncate(value, max_cell_chars)
            for value in rel_values
        ])

    rows = tuple(
        {field.field_id: value for field, value in zip(fields, row, strict=True)}
        for row in zip(*relation_columns, strict=True)
    ) if relation_columns and relation_indices else ()
    return OntologyContext(
        dataset_id=dataset_id,
        fields=tuple(fields),
        sample_rows=rows,
    )


def compact_payload(
    context: OntologyContext,
    table_name: str,
    *,
    max_chars: int = 60000,
) -> str:
    """字段带 examples；另附少量 relation_samples 供跨字段关系参考。"""
    payload = json.dumps({
        "table_name": table_name,
        "fields": [
            {
                "field_id": field.field_id,
                "name": field.name,
                "physical_type": field.physical_type,
                "examples": list(field.examples),
            }
            for field in context.fields
        ],
        "relation_samples": [
            {field.field_id: row.get(field.field_id) for field in context.fields}
            for row in context.sample_rows
        ],
    }, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    if len(payload) > max_chars:
        raise ValueError("Context exceeds character budget; reduce sample size")
    return payload
