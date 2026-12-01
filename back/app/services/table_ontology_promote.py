"""将整表本体已确认映射晋升为 GIR 可消费的 Feedback + 默认 ConceptPolicy。"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from odge.evolution.models import Feedback
from odge.governance_ir.ontology_rules_v2 import ConceptPolicy
from odge.ontology.concepts import Concept, OntologySnapshot
from odge.profiling.models import PhysicalType
from odge.semantic.type_system import SemanticType

_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
_PHYSICAL: set[str] = {
    "unknown", "boolean", "integer", "decimal", "date", "datetime", "string",
}


def normalize_label(value: str) -> str:
    return unicodedata.normalize("NFKC", value or "").strip().casefold()


def _as_physical(value: str) -> PhysicalType:
    return value if value in _PHYSICAL else "unknown"  # type: ignore[return-value]


def infer_semantic_type(label: str, field_names: list[str]) -> SemanticType:
    text = " ".join([label, *field_names]).casefold()
    rules: list[tuple[tuple[str, ...], SemanticType]] = [
        (("patient_id", "pat_id", "患者编号", "患者id", "person_id"), SemanticType.PERSON_IDENTIFIER),
        (("patient_name", "姓名", "person_name"), SemanticType.PERSON_NAME),
        (("phone", "mobile", "手机", "电话"), SemanticType.PHONE),
        (("email", "邮箱"), SemanticType.EMAIL),
        (("birth", "生日", "出生"), SemanticType.BIRTH_DATE),
        (("admission", "入院"), SemanticType.ADMISSION_TIME),
        (("date", "时间", "日期"), SemanticType.DATE),
        (("lab", "检验", "afp", "指标"), SemanticType.LAB_MEASUREMENT),
        (("amount", "金额", "费用"), SemanticType.AMOUNT),
        (("qty", "数量", "剂量"), SemanticType.QUANTITY),
        (("measure", "测量", "血压", "心率"), SemanticType.MEASUREMENT),
        (("bool", "是否", "flag"), SemanticType.BOOLEAN),
        (("id", "编号", "编码", "code"), SemanticType.IDENTIFIER),
        (("类别", "分组", "group", "category", "性别", "gender"), SemanticType.CATEGORY),
    ]
    for keys, kind in rules:
        if any(k in text for k in keys):
            return kind
    return SemanticType.UNKNOWN


def _index_concepts(snapshot: OntologySnapshot) -> dict[str, Concept]:
    by_alias: dict[str, Concept] = {}
    for concept in snapshot.concepts:
        for alias in (concept.label, *concept.aliases):
            key = normalize_label(alias)
            if key and key not in by_alias:
                by_alias[key] = concept
    return by_alias


def _sanitize_concept_id(raw: str, used: set[str]) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", (raw or "").strip())[:128]
    if not cleaned or not _SAFE_ID.match(cleaned):
        cleaned = f"draft.{uuid4().hex[:12]}"
    candidate = cleaned
    n = 1
    while candidate in used:
        suffix = f".{n}"
        candidate = (cleaned[: 128 - len(suffix)] + suffix)
        n += 1
    return candidate


def merge_draft_concepts(
    snapshot: OntologySnapshot,
    *,
    draft_concepts: list[dict[str, Any]],
    confirmed_fields: list[dict[str, Any]],
) -> tuple[OntologySnapshot, dict[str, str], bool]:
    """对齐/并入草案概念。返回 (snapshot, draft_id→snapshot_id, changed)."""
    by_alias = _index_concepts(snapshot)
    concepts = {c.concept_id: c for c in snapshot.concepts}
    id_map: dict[str, str] = {}
    changed = False

    fields_by_concept: dict[str, list[dict[str, Any]]] = {}
    for field in confirmed_fields:
        cid = field.get("concept_id")
        if cid:
            fields_by_concept.setdefault(cid, []).append(field)

    for raw in draft_concepts:
        draft_id = str(raw.get("concept_id") or "")
        label = str(raw.get("label") or "").strip()
        if not draft_id or not label:
            continue
        related = fields_by_concept.get(draft_id, [])
        if not related:
            continue
        physicals = {_as_physical(str(f.get("physical_type") or "unknown")) for f in related}
        names = [str(f.get("name") or "") for f in related]
        matched = by_alias.get(normalize_label(label))
        if matched is not None:
            id_map[draft_id] = matched.concept_id
            needed = frozenset(physicals) - matched.physical_types
            if needed:
                concepts[matched.concept_id] = matched.model_copy(
                    update={"physical_types": frozenset(matched.physical_types | needed)},
                )
                changed = True
            continue
        new_id = draft_id if draft_id not in concepts else _sanitize_concept_id(draft_id, set(concepts))
        if new_id != draft_id and new_id in concepts:
            new_id = _sanitize_concept_id(f"draft.{label}", set(concepts))
        concept = Concept(
            concept_id=new_id,
            label=label[:200],
            aliases=tuple(
                a for a in {
                    *(str(f.get("business_name") or "").strip() for f in related),
                    *(str(f.get("name") or "").strip() for f in related),
                }
                if a and normalize_label(a) != normalize_label(label)
            )[:8],
            semantic_type=infer_semantic_type(label, names),
            physical_types=frozenset(physicals),
        )
        concepts[new_id] = concept
        by_alias[normalize_label(label)] = concept
        id_map[draft_id] = new_id
        changed = True

    if not changed:
        return snapshot, id_map, False
    next_snapshot = OntologySnapshot(
        ontology_id=snapshot.ontology_id,
        version=snapshot.version,
        concepts=tuple(concepts[cid] for cid in sorted(concepts)),
    )
    return next_snapshot, id_map, True


def build_feedback_rows(
    *,
    project_id: str,
    dataset,
    reviewer_id: str,
    snapshot: OntologySnapshot,
    confirmed_fields: list[dict[str, Any]],
    concept_id_map: dict[str, str],
) -> list[Feedback]:
    rows: list[Feedback] = []
    now = datetime.now(timezone.utc)
    for field in confirmed_fields:
        draft_cid = str(field.get("concept_id") or "")
        concept_id = concept_id_map.get(draft_cid, draft_cid)
        if concept_id not in {c.concept_id for c in snapshot.concepts}:
            raise ValueError(f"Unmapped concept for field {field.get('field_id')}")
        physical = _as_physical(str(field.get("physical_type") or "unknown"))
        concept = next(c for c in snapshot.concepts if c.concept_id == concept_id)
        if concept.physical_types and physical not in concept.physical_types:
            raise ValueError(f"Physical type incompatible for {field.get('field_id')}")
        rows.append(
            Feedback(
                feedback_id=uuid4().hex,
                project_id=project_id,
                source_id=dataset.source_id,
                table_id=dataset.id,
                snapshot_id=dataset.id,
                field_id=str(field["field_id"]),
                field_name=str(field.get("name") or field["field_id"]),
                physical_type=physical,
                ontology_id=snapshot.ontology_id,
                ontology_version=snapshot.version,
                reviewer_id=reviewer_id,
                reviewed_at=now,
                decision="correct",
                concept_id=concept_id,
            )
        )
    return rows


def default_policies(concept_ids: list[str]) -> list[ConceptPolicy]:
    ordered = sorted(set(concept_ids))
    # 默认只去空格；必填/唯一由规则包显式配置，避免空列拖垮整表。
    return [
        ConceptPolicy(concept_id=cid, normalize="trim", cast=None, required=False, redact=False)
        for cid in ordered
    ]


def collect_confirmed(result: dict[str, Any]) -> list[dict[str, Any]]:
    """从草案 result 收集可晋升字段。"""
    draft = result.get("draft") or {}
    reviews = result.get("reviews") or {}
    business_names = result.get("business_names") or {}
    fields = {f["field_id"]: f for f in result.get("fields") or [] if isinstance(f, dict)}
    mappings = {
        m["field_id"]: m
        for m in (draft.get("mappings") or [])
        if isinstance(m, dict) and m.get("field_id")
    }
    concepts = {
        c["concept_id"]: c
        for c in (draft.get("concepts") or [])
        if isinstance(c, dict) and c.get("concept_id")
    }
    confirmed: list[dict[str, Any]] = []
    for field_id, status in reviews.items():
        if status != "confirmed":
            continue
        mapping = mappings.get(field_id)
        field = fields.get(field_id)
        if not mapping or not field:
            continue
        concept_id = mapping.get("concept_id")
        business = (business_names.get(field_id) or mapping.get("business_name") or "").strip()
        description = str(mapping.get("description") or "").strip()
        if not concept_id or not business or not description:
            raise ValueError(f"Confirmed field incomplete: {field_id}")
        if concept_id not in concepts:
            raise ValueError(f"Unknown concept for field {field_id}")
        confirmed.append({
            "field_id": field_id,
            "name": field.get("name") or field_id,
            "physical_type": field.get("physical_type") or "unknown",
            "business_name": business,
            "description": description,
            "concept_id": concept_id,
            "concept_label": concepts[concept_id].get("label") or concept_id,
        })
    return confirmed
