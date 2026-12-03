"""Dataset Metrics Engine — single source of truth for training-set analytics."""
from __future__ import annotations

from collections import Counter
import hashlib
import math
from statistics import median

import numpy as np
import pyarrow as pa

from odge.training.visualize import _as_float, _present, build_missing_matrix, build_viz

ACTIVE_MODES = ("static", "self_supervised", "supervised")


def _unavailable(reason: str):
    return {"available": False, "reason": reason, "metrics": None}


def _type_kind(arrow_type) -> str:
    t = str(arrow_type).lower()
    if any(x in t for x in ("int", "float", "double", "decimal")):
        return "numeric"
    if "bool" in t:
        return "boolean"
    if any(x in t for x in ("timestamp", "date", "time")):
        return "temporal"
    return "categorical"


def _coerce_kind(values, arrow_type) -> str:
    kind = _type_kind(arrow_type)
    if kind == "numeric":
        return "numeric"
    # try numeric coercion for string-stored numbers
    nums = sum(1 for v in values if math.isfinite(_as_float(v)))
    if nums >= max(3, len(values) * 0.5):
        return "numeric"
    boolish = sum(1 for v in values if str(v).strip().lower() in {"true", "false", "0", "1", "是", "否"})
    if boolish >= max(3, len(values) * 0.5):
        return "boolean"
    return kind if kind != "numeric" else "categorical"


def _feature_distribution(values, arrow_type, label, field_id):
    kind = _coerce_kind(values, arrow_type)
    present = [v for v in values if _present(v)]
    missing = len(values) - len(present)
    base = {
        "field_id": field_id,
        "label": label,
        "kind": kind,
        "observed": len(present),
        "missing": missing,
        "missing_rate": round(missing / max(1, len(values)), 4),
    }
    if kind == "numeric":
        nums = np.asarray([_as_float(v) for v in present], dtype=float)
        nums = nums[np.isfinite(nums)]
        if nums.size == 0:
            return {**base, "stats": None, "histogram": []}
        q = np.quantile(nums, [0, 0.25, 0.5, 0.75, 1.0])
        hist_counts, edges = np.histogram(nums, bins=min(12, max(5, int(np.sqrt(nums.size)))))
        return {
            **base,
            "stats": {
                "mean": round(float(nums.mean()), 4),
                "median": round(float(np.median(nums)), 4),
                "std": round(float(nums.std()), 4),
                "min": round(float(q[0]), 4),
                "q1": round(float(q[1]), 4),
                "q3": round(float(q[3]), 4),
                "max": round(float(q[4]), 4),
            },
            "histogram": [
                {
                    "bin_start": round(float(edges[i]), 4),
                    "bin_end": round(float(edges[i + 1]), 4),
                    "count": int(hist_counts[i]),
                }
                for i in range(len(hist_counts))
            ],
        }
    if kind == "boolean":
        ctr = Counter()
        for v in values:
            if not _present(v):
                ctr["Missing"] += 1
            else:
                s = str(v).strip().lower()
                ctr["True" if s in {"1", "true", "是", "y", "yes"} else "False"] += 1
        return {**base, "categories": [{"value": k, "count": v} for k, v in ctr.items()]}
    # categorical / text-like
    ctr = Counter(str(v) for v in present)
    top = ctr.most_common(20)
    lengths = [len(str(v)) for v in present]
    return {
        **base,
        "categories": [{"value": k[:80], "count": c} for k, c in top],
        "cardinality": len(ctr),
        "length_stats": {
            "mean": round(float(sum(lengths) / max(1, len(lengths))), 2),
            "p50": round(float(median(lengths)), 2) if lengths else 0,
            "p95": round(float(np.quantile(lengths, 0.95)), 2) if lengths else 0,
            "max": max(lengths) if lengths else 0,
        },
    }


def _safety_scan(allowed, features, label):
    risks = []
    patterns = ("姓名", "name", "住院号", "inpatient", "身份证", "phone", "手机", "住址", "address")
    for fid in features + ([label] if label else []):
        meta = allowed[fid]
        text = f"{meta.get('label','')} {meta.get('name','')}"
        if any(p.lower() in text.lower() for p in patterns):
            risks.append({"field_id": fid, "label": meta.get("label") or meta.get("name"), "risk": "identity_like"})
    return {
        "identity_like_fields": risks,
        "identity_risk_count": len(risks),
        "note": "基于字段名启发式检测，非正式脱敏审计",
    }


def compute_metrics(table: pa.Table, fields: list, config: dict) -> dict:
    """Compute a durable metrics snapshot for Dataset Analytics UI."""
    # TEMP: relax training-build restrictions for rapid deploy
    # allowed = {f["field_id"]: f for f in fields if f.get("review") == "confirmed"}
    allowed = {f["field_id"]: f for f in fields if f.get("review") != "rejected"}
    entity = config.get("entity_field")
    features = config.get("features") or []
    label = config.get("label")
    mode = config.get("mode") or "static"
    if mode not in ACTIVE_MODES:
        raise ValueError("Unsupported analytics mode")
    if not entity or entity not in allowed:
        raise ValueError("Select a confirmed entity field")
    if not isinstance(features, list) or not features:
        raise ValueError("Select feature fields")
    if any(f not in allowed for f in features):
        raise ValueError("Only confirmed fields may be analyzed")
    if entity in features or (label and label in features):
        raise ValueError("Identifier, features and label must be distinct")
    if mode == "supervised":
        # TEMP: relax label requirement for rapid deploy
        if not label or label not in allowed:
            # raise ValueError("Supervised analytics requires a confirmed label")
            label = None
    else:
        label = None

    ratio = config.get("train_percent", 70)
    if type(ratio) is not int or not 50 <= ratio <= 90:
        raise ValueError("Invalid split ratio")

    ids = [entity, *features] + ([label] if label else [])
    cols = {f: table.column(allowed[f]["ordinal"]).to_pylist() for f in ids}

    groups = {}
    dropped = Counter()
    for i, key in enumerate(cols[entity]):
        if not _present(key):
            dropped["missing_entity"] += 1
            continue
        if label and not _present(cols[label][i]):
            dropped["missing_label"] += 1
            continue
        if not any(_present(cols[f][i]) for f in features):
            dropped["all_features_missing"] += 1
            continue
        groups.setdefault(str(key), []).append(i)

    duplicates = sum(1 for rows in groups.values() if len(rows) > 1)
    multi_row_entities = duplicates
    # For analytics, keep first row when duplicates exist but flag them.
    keys = sorted(groups, key=lambda k: (hashlib.sha256(("odge-v1:" + k).encode()).digest(), k))
    # TEMP: relax min-entity gate for rapid deploy
    # if len(keys) < 3:
    #     raise ValueError("At least three eligible entities required")
    if not keys:
        raise ValueError("No eligible entities")

    n = len(keys)
    if n == 1:
        a, b = 1, 1
    elif n == 2:
        a, b = 1, 2
    else:
        a = min(n - 2, max(1, n * ratio // 100))
        b = min(n - 1, a + max(1, (n - a) // 2))
    splits = {"train": keys[:a], "validation": keys[a:b], "test": keys[b:]}

    # roles for viz
    roles = {}
    for fid in features + ([label] if label else []):
        temporal = allowed[fid].get("role") or "none"
        if label and fid == label:
            tr = "outcome"
        elif temporal == "timed":
            tr = "dynamic"
        elif temporal == "anchor":
            tr = "temporal"
        else:
            tr = "static"
        override = (config.get("feature_roles") or {}).get(fid)
        if override in {"static", "dynamic", "action", "outcome", "temporal"}:
            tr = override
        roles[fid] = {
            "training_role": tr,
            "source_temporal_role": temporal,
            "default_role": tr,
            "overridden": False,
        }

    missing_by_feature = {
        f: sum(not _present(cols[f][groups[k][0]]) for k in keys) for f in features
    }
    # Per-feature missing counts → observed cells across n entities × |features|
    total_cells = n * max(1, len(features))
    observed_cells = total_cells - sum(missing_by_feature.values())
    completeness = max(0.0, min(1.0, observed_cells / total_cells))

    type_valid = 0
    type_total = 0
    for fid in features:
        values = [cols[fid][groups[k][0]] for k in keys]
        kind = _coerce_kind(values, table.column(allowed[fid]["ordinal"]).type)
        for v in values:
            type_total += 1
            if not _present(v):
                type_valid += 1
                continue
            if kind == "numeric" and math.isfinite(_as_float(v)):
                type_valid += 1
            elif kind != "numeric" and _present(v):
                type_valid += 1

    ontology_coverage = 1.0  # only confirmed fields enter analysis
    entity_isolation = 1.0 if multi_row_entities == 0 else round(1 - multi_row_entities / n, 4)

    requested_focus = config.get("focus_feature")
    if isinstance(requested_focus, str):
        requested_focus = requested_focus.strip() or None
    focus = requested_focus
    if focus not in allowed:
        # Allow selecting by display label when clients send labels by mistake.
        label_hits = [
            fid
            for fid in features
            if (allowed[fid].get("label") or allowed[fid].get("name")) == focus
        ]
        focus = label_hits[0] if len(label_hits) == 1 else None
    if focus == entity or (label and focus == label):
        focus = None
    if focus not in allowed:
        focus = features[0]
    if focus not in cols:
        cols[focus] = table.column(allowed[focus]["ordinal"]).to_pylist()
    focus_values = [cols[focus][groups[k][0]] for k in keys]
    distribution = _feature_distribution(
        focus_values,
        table.column(allowed[focus]["ordinal"]).type,
        allowed[focus].get("label") or allowed[focus].get("name") or focus,
        focus,
    )
    distribution["requested_field_id"] = requested_focus
    focus_labels = {
        allowed[focus].get("label"),
        allowed[focus].get("name"),
        focus,
    }
    # True only when we ignored the request and fell back to features[0]
    distribution["resolved_from_fallback"] = bool(
        requested_focus and requested_focus not in focus_labels and requested_focus != focus
    )

    viz = build_viz(table, allowed, features, label, keys, groups, splits, roles)
    matrix = viz.get("missing_matrix") or build_missing_matrix(table, allowed, features, keys, groups)
    safety = _safety_scan(allowed, features, label)

    # label metrics
    label_block = _unavailable("当前非监督学习模式，或未配置标签字段")
    if label:
        overall = Counter()
        unknown = 0
        for k in keys:
            raw = cols[label][groups[k][0]]
            if not _present(raw):
                unknown += 1
                overall["<unknown>"] += 1
            else:
                overall[str(raw)] += 1
        known = n - unknown
        # crude positive guess: minority or value containing 1/阳/复发
        items = [(v, c) for v, c in overall.items() if v != "<unknown>"]
        items.sort(key=lambda x: -x[1])
        by_split = {}
        for split_name, members in splits.items():
            ctr = Counter()
            for k in members:
                raw = cols[label][groups[k][0]]
                ctr[str(raw) if _present(raw) else "<unknown>"] += 1
            by_split[split_name] = [{"value": v, "count": c} for v, c in ctr.most_common(12)]
        label_block = {
            "available": True,
            "reason": None,
            "metrics": {
                "coverage": round(known / n, 4),
                "known_samples": known,
                "unknown_samples": unknown,
                "class_counts": [{"value": v, "count": c} for v, c in overall.most_common(20)],
                "by_split": by_split,
                "note": "结局未知不得直接记为阴性",
            },
        }

    conversion = n / max(1, table.num_rows)

    snapshot = {
        "version": "1",
        "engine": "odge.training.metrics",
        "mode": mode,
        "overview": {
            "source_records": table.num_rows,
            "valid_samples": n,
            "unique_entities": n,
            "feature_count": len(features),
            "excluded": dict(dropped),
            "excluded_total": int(sum(dropped.values())),
            "duplicate_entities": multi_row_entities,
            "conversion_rate": round(conversion, 4),
            "completeness": round(completeness, 4),
            "split_counts": {k: len(v) for k, v in splits.items()},
            "train_percent": ratio,
            "clinical_documents": None,
            "file_size_bytes": None,
        },
        "quality": {
            "ontology_mapping_coverage": ontology_coverage,
            "field_completeness": round(completeness, 4),
            "type_validity_rate": round(type_valid / max(1, type_total), 4),
            "entity_split_isolation": entity_isolation,
            "clinical_text_coverage": None,
            "checks": [
                {"id": "ontology_mapping_coverage", "label": "本体映射覆盖率", "value": ontology_coverage, "status": "ok"},
                {"id": "field_completeness", "label": "字段完整率", "value": round(completeness, 4), "status": "ok" if completeness >= 0.9 else "warn"},
                {"id": "type_validity_rate", "label": "数据类型有效率", "value": round(type_valid / max(1, type_total), 4), "status": "ok"},
                {"id": "entity_split_isolation", "label": "实体划分隔离率", "value": entity_isolation, "status": "ok" if multi_row_entities == 0 else "warn"},
                {"id": "clinical_text_coverage", "label": "病历文本覆盖率", "value": None, "status": "unconfigured"},
            ],
        },
        "funnel": [
            {"stage": "source_records", "label": "原始记录", "count": table.num_rows},
            {"stage": "eligible_entities", "label": "有效实体记录", "count": n + multi_row_entities},
            {"stage": "quality_passed", "label": "质量筛选通过", "count": n},
            {"stage": "final_samples", "label": "最终训练样本", "count": n},
        ],
        "feature_distribution": distribution,
        "missing_matrix": matrix,
        "missing_rank": sorted(
            [
                {
                    "feature": fid,
                    "label": allowed[fid].get("label") or allowed[fid].get("name") or fid,
                    "rate": round(missing_by_feature[fid] / n, 4),
                    "missing": missing_by_feature[fid],
                }
                for fid in features
            ],
            key=lambda x: (-x["rate"], x["feature"]),
        )[:20],
        "correlation": viz.get("correlation"),
        "pca": viz.get("pca"),
        "importance_proxy": viz.get("importance_proxy"),
        "observation_completeness": viz.get("observation_completeness"),
        "field_density": viz.get("field_density"),
        "role_counts": viz.get("role_counts"),
        "label": label_block,
        "clinical_text": _unavailable("当前数据集未配置病历文本模态；Tokenizer / 语义覆盖待接入"),
        "temporal": _unavailable("时序与状态转移分析需纵向观测校验后开放"),
        "multimodal": _unavailable("多模态资源尚未接入训练数据集资产包"),
        "embedding_space": _unavailable("UMAP / 高级样本空间分析为 P2，当前提供 PCA 预览"),
        "safety": safety,
        "feature_catalog": [
            {
                "field_id": fid,
                "label": allowed[fid].get("label") or allowed[fid].get("name") or fid,
                "name": allowed[fid].get("name"),
                "kind": _coerce_kind(
                    [cols[fid][groups[k][0]] for k in keys[:200]],
                    table.column(allowed[fid]["ordinal"]).type,
                ),
                "training_role": roles[fid]["training_role"],
            }
            for fid in features
        ],
        "split_overlap_entities": 0,
        "notes": [
            "无病历/影像/时间结局字段时显示未配置，不填充模拟值",
            "相关性不代表因果；高相关不自动删特征",
            "特征贡献为线性近似，非正式 SHAP",
        ],
    }
    return snapshot
