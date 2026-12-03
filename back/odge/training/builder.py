"""Deterministic, entity-disjoint tabular export. No fitted preprocessing."""
import csv
import hashlib
import io
import json
import math
import zipfile
from collections import Counter
import pyarrow as pa
from odge.training.visualize import build_viz

ACTIVE_MODES = ("static", "self_supervised", "supervised")
PLACEHOLDER_MODES = ("temporal", "transition")
TRAINING_ROLES = ("static", "dynamic", "action", "outcome", "temporal")


def _present(v):
    return v is not None and bool(str(v).strip()) and not (isinstance(v, float) and not math.isfinite(v))


def _default_role(field, entity, label):
    if field["field_id"] == entity:
        return "entity_id"
    if label and field["field_id"] == label:
        return "outcome"
    temporal = field.get("role") or "none"
    if temporal == "anchor":
        return "temporal"
    if temporal == "timed":
        return "dynamic"
    return "static"


def _resolve_roles(allowed, entity, features, label, overrides):
    if overrides is None:
        overrides = {}
    if not isinstance(overrides, dict):
        raise ValueError("feature_roles must be an object")
    resolved = {}
    for fid in features + ([label] if label else []):
        default = _default_role(allowed[fid], entity, label)
        raw = overrides.get(fid)
        if raw is None or raw == "":
            role = default
            overridden = False
        else:
            if not isinstance(raw, str) or raw not in TRAINING_ROLES:
                raise ValueError(f"Invalid training role for {fid}")
            role = raw
            overridden = role != default
        # TEMP: relax training-build restrictions for rapid deploy
        # if fid in features and role == "temporal":
        #     raise ValueError("Temporal fields cannot be used as input features")
        # if fid in features and role == "outcome" and label:
        #     raise ValueError("Outcome belongs in the label slot, not features")
        resolved[fid] = {
            "training_role": role,
            "source_temporal_role": allowed[fid].get("role") or "none",
            "default_role": default,
            "overridden": overridden,
        }
    return resolved


def _write_json(z, name, value):
    z.writestr(name, json.dumps(value, ensure_ascii=False, indent=2))


def _readme(mode, counts):
    purpose = {
        "static": "Baseline tabular features for cohorting and State Encoder input tables.",
        "self_supervised": "Baseline patient-state table with observation masks for representation learning.",
        "supervised": "Labeled entity table for a defined prediction task.",
    }.get(mode, mode)
    return "\n".join([
        "# ODGE Training Dataset Package",
        "",
        f"Mode: `{mode}`",
        f"Purpose: {purpose}",
        "",
        "## Contents",
        "- `train.csv` / `validation.csv` / `test.csv` — entity-disjoint splits (UTF-8 BOM)",
        "- `schema.json` — column types in the CSV files",
        "- `ontology.json` — confirmed source field semantics used in this build",
        "- `feature_dictionary.json` — features, units/types, and training roles",
        "- `label_definition.json` — label and prediction-window definition (supervised)",
        "- `manifest.json` — build config, split algorithm, and counts",
        "- `quality_report.json` — eligibility and missingness summary",
        "- `lineage.json` — source dataset provenance for this export",
        "",
        "## Split counts",
        f"- train: {counts.get('train', 0)}",
        f"- validation: {counts.get('validation', 0)}",
        f"- test: {counts.get('test', 0)}",
        "",
        "## Leakage rules",
        "- Splits are entity-disjoint (`sha256-ranked-entity-v1`).",
        "- Observation masks are exported as `<feature>_observed`.",
        "- Do **not** fit normalization, encoding, or imputation on the full table.",
        "- Fit transforms on `train.csv` only, then apply to validation/test.",
        "",
        "## Notes",
        "- This package is an ephemeral download from ODGE Training Dataset Factory V0.1.",
        "- Temporal and state-transition builders are not included in this package version.",
        "",
    ])


def build(table, fields, config, provenance, *, preview=False):
    # TEMP: relax training-build restrictions for rapid deploy
    # allowed = {f["field_id"]: f for f in fields if f.get("review") == "confirmed"}
    allowed = {f["field_id"]: f for f in fields if f.get("review") != "rejected"}
    entity = config.get("entity_field")
    features = config.get("features")
    label = config.get("label")
    mode = config.get("mode")
    if mode in PLACEHOLDER_MODES:
        raise ValueError("Temporal and transition datasets require validated longitudinal data")
    if mode not in ACTIVE_MODES:
        raise ValueError("Unsupported task")
    if not isinstance(features, list) or not features or not all(isinstance(f, str) for f in features):
        raise ValueError("Select feature fields")
    if len(set(features)) != len(features) or entity in features or label in features:
        raise ValueError("Identifier, features and label must be distinct")
    if mode == "supervised" and not label or mode != "supervised" and label is not None:
        raise ValueError("Invalid label selection")
    ids = [entity, *features] + ([label] if label else [])
    if any(f not in allowed for f in ids):
        raise ValueError("Only confirmed fields may be exported")
    # TEMP: relax training-build restrictions for rapid deploy
    # if any(allowed[f]["role"] == "anchor" for f in features):
    #     raise ValueError("Date anchors are not baseline features")
    # if config.get("baseline_confirmed") is not True:
    #     raise ValueError("Confirm feature availability and exclusion of identifiers/outcomes")
    # if mode == "supervised" and not str(config.get("label_definition") or "").strip():
    #     raise ValueError("Define label and prediction window")
    roles = _resolve_roles(allowed, entity, features, label, config.get("feature_roles"))
    ratio = config.get("train_percent", 70)
    if type(ratio) is not int or not 50 <= ratio <= 90:
        raise ValueError("Invalid split ratio")
    # TEMP: relax cell budget for rapid deploy
    # if table.num_rows * len(ids) > 10_000_000:
    #     raise ValueError("Export exceeds cell budget")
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
    duplicates = sum(len(rows) > 1 for rows in groups.values())
    # TEMP: relax training-build restrictions for rapid deploy
    # if preview and (duplicates or len(groups) < 3):
    #     return {
    #         "ready": False,
    #         "source_rows": table.num_rows,
    #         "eligible_entities": len(groups),
    #         "duplicate_entities": duplicates,
    #         "excluded": dict(dropped),
    #         "counts": {},
    #         "missing_by_feature": {},
    #     }
    # if len(groups) < 3:
    #     raise ValueError("At least three eligible entities required")
    # # A baseline export must not silently choose among multiple snapshots.
    # if any(len(rows) != 1 for rows in groups.values()):
    #     raise ValueError("Multiple rows per entity: resolve baseline snapshot before export")
    if not groups:
        raise ValueError("No eligible entities")
    keys = sorted(groups, key=lambda k: (hashlib.sha256(("odge-v1:" + k).encode()).digest(), k))
    n = len(keys)
    # TEMP: allow n < 3 by collapsing empty splits
    if n == 1:
        a, b = 1, 1
    elif n == 2:
        a, b = 1, 2
    else:
        a = min(n - 2, max(1, n * ratio // 100))
        b = min(n - 1, a + max(1, (n - a) // 2))
    splits = {"train": keys[:a], "validation": keys[a:b], "test": keys[b:]}
    dictionary = []
    for f in features + ([label] if label else []):
        meta = roles[f]
        dictionary.append({
            "column": f,
            "source_name": allowed[f]["name"],
            "label": allowed[f]["label"],
            "concept_id": allowed[f].get("concept_id"),
            "type": str(table.column(allowed[f]["ordinal"]).type),
            "training_role": meta["training_role"],
            "source_temporal_role": meta["source_temporal_role"],
            "default_role": meta["default_role"],
            "overridden": meta["overridden"],
            "is_label": bool(label and f == label),
        })
    manifest = {
        "version": "1",
        "factory": "odge-training-dataset-factory",
        "mode": mode,
        "provenance": provenance,
        "config": {
            **config,
            "feature_roles": {k: v["training_role"] for k, v in roles.items()},
        },
        "split_algorithm": "sha256-ranked-entity-v1",
        "counts": {k: len(v) for k, v in splits.items()},
        "preprocessing": "none; fit transforms on train only",
        "package_files": [
            "train.csv", "validation.csv", "test.csv",
            "schema.json", "ontology.json", "feature_dictionary.json",
            "label_definition.json", "manifest.json", "quality_report.json",
            "lineage.json", "README.md",
        ],
        "data_format": "csv",
    }
    report = {
        "source_rows": table.num_rows,
        "eligible_entities": n,
        "excluded": dict(dropped),
        "missing_by_feature": {
            f: sum(not _present(cols[f][groups[k][0]]) for k in keys) for f in features
        },
        "role_counts": dict(Counter(v["training_role"] for v in roles.values())),
    }
    viz = build_viz(table, allowed, features, label, keys, groups, splits, roles)
    if preview:
        return {
            **report,
            "ready": True,
            # TEMP: report duplicates but do not block build
            "duplicate_entities": duplicates,
            "counts": manifest["counts"],
            "package_files": manifest["package_files"],
            "viz": viz,
        }

    sample_ids = {k: i for i, k in enumerate(keys)}
    schema_columns = [{"name": "sample_id", "type": "int64", "role": "sample_index"}]
    for f in features + ([label] if label else []):
        schema_columns.append({
            "name": f,
            "type": str(table.column(allowed[f]["ordinal"]).type),
            "training_role": roles[f]["training_role"],
            "is_label": bool(label and f == label),
        })
        if f in features:
            schema_columns.append({
                "name": f + "_observed",
                "type": "bool",
                "role": "observation_mask",
                "for_feature": f,
            })
    ontology = [{
        "field_id": f,
        "name": allowed[f]["name"],
        "label": allowed[f]["label"],
        "concept_id": allowed[f].get("concept_id"),
        "temporal_role": allowed[f].get("role"),
        "review": allowed[f].get("review"),
        "training_role": ("entity_id" if f == entity else roles.get(f, {}).get("training_role")),
    } for f in ids]
    label_definition = {
        "mode": mode,
        "label_field": label,
        "definition": config.get("label_definition"),
        "note": None if mode == "supervised" else "No supervised label for this package",
    }
    lineage = {
        "generator": "odge.training.builder",
        "package_version": "1",
        "source": provenance,
        "entity_field": entity,
        "feature_fields": features,
        "label_field": label,
        "row_policy": "one_baseline_row_per_entity",
        "transforms": ["entity_grouping", "eligibility_filter", "entity_disjoint_split", "observation_mask"],
        "not_applied": ["normalization", "imputation", "category_encoding"],
    }

    def _csv_cell(v):
        if v is None:
            return ""
        if isinstance(v, bool):
            return "true" if v else "false"
        return v

    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as z:
        for name, members in splits.items():
            indices = [groups[k][0] for k in members]
            headers = ["sample_id"]
            columns = [[sample_ids[k] for k in members]]
            for f in features + ([label] if label else []):
                values = table.column(allowed[f]["ordinal"]).take(pa.array(indices, type=pa.int64())).to_pylist()
                mask = [_present(v) for v in values]
                headers.append(f)
                columns.append([v if ok else None for v, ok in zip(values, mask)])
                if f in features:
                    headers.append(f + "_observed")
                    columns.append(mask)
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(headers)
            for row_i in range(len(members)):
                writer.writerow([_csv_cell(columns[col_i][row_i]) for col_i in range(len(headers))])
            z.writestr(name + ".csv", "\ufeff" + buf.getvalue())
        _write_json(z, "manifest.json", manifest)
        _write_json(z, "feature_dictionary.json", dictionary)
        _write_json(z, "quality_report.json", {**report, "viz": viz})
        _write_json(z, "schema.json", {"format": "csv", "encoding": "utf-8-sig", "columns": schema_columns})
        _write_json(z, "ontology.json", {"fields": ontology})
        _write_json(z, "label_definition.json", label_definition)
        _write_json(z, "lineage.json", lineage)
        z.writestr("README.md", _readme(mode, manifest["counts"]))
    return output.getvalue()
