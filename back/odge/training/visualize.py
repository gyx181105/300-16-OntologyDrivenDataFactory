"""Lightweight training-set diagnostics for preview charts. No fitted model registry."""
from __future__ import annotations

from collections import Counter
import math
import numpy as np


def _present(v):
    return v is not None and bool(str(v).strip()) and not (isinstance(v, float) and not math.isfinite(v))


def _as_float(v):
    if not _present(v):
        return np.nan
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float)) and math.isfinite(float(v)):
        return float(v)
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return np.nan


def _labels(allowed, field_ids):
    return {fid: allowed[fid].get("label") or allowed[fid].get("name") or fid for fid in field_ids}


def build_missing_matrix(table, allowed, features, keys, groups, *, max_rows=60, max_cols=None):
    """Missing Value Matrix: all selected features as columns; sample rows.

    Columns = every confirmed training feature (unless max_cols caps them).
    Ordered by missing rate (high → low) so sparse fields are easy to spot.
    Rows remain sampled for readability; prefer entities that have missing cells.
    """
    usable = [fid for fid in features if fid in allowed]
    if not usable or not keys:
        return {
            "entity_ids": [],
            "features": [],
            "grid": [],
            "sampled_rows": 0,
            "sampled_cols": 0,
            "note": "抽样展示 · 0 × 0",
        }

    miss_counts = []
    for fid in usable:
        col = table.column(allowed[fid]["ordinal"])
        miss = sum(not _present(col[groups[k][0]].as_py()) for k in keys)
        miss_counts.append((miss, fid))
    miss_counts.sort(key=lambda t: (-t[0], t[1]))
    cols = [fid for _, fid in miss_counts]
    if max_cols is not None:
        cols = cols[: max(1, int(max_cols))]

    def row_missing_count(k: str) -> int:
        i = groups[k][0]
        return sum(not _present(table.column(allowed[fid]["ordinal"])[i].as_py()) for fid in cols)

    scored = [(row_missing_count(k), k) for k in keys]
    scored.sort(key=lambda t: (-t[0], t[1]))
    with_miss = [k for m, k in scored if m > 0]
    complete = [k for m, k in scored if m == 0]
    sample_keys = with_miss[:max_rows]
    if len(sample_keys) < max_rows:
        sample_keys.extend(complete[: max_rows - len(sample_keys)])
    sample_keys = sample_keys[:max_rows]

    grid = []
    for k in sample_keys:
        i = groups[k][0]
        grid.append(
            [1 if _present(table.column(allowed[fid]["ordinal"])[i].as_py()) else 0 for fid in cols]
        )

    miss_cells = sum(1 for row in grid for v in row if not v)
    total_cells = max(1, len(grid) * max(1, len(cols)))
    all_features = len(cols) >= len(usable)
    note = (
        f"{'全部特征' if all_features else '部分特征'} · 抽样 {len(sample_keys)} 行 × {len(cols)} 列"
    )
    if miss_cells == 0:
        note += " · 当前样本中均完整"
    else:
        note += f" · 缺失格 {miss_cells}/{total_cells}"

    return {
        "entity_ids": sample_keys,
        "features": [
            {"field_id": fid, "label": allowed[fid].get("label") or allowed[fid].get("name") or fid}
            for fid in cols
        ],
        "grid": grid,
        "sampled_rows": len(sample_keys),
        "sampled_cols": len(cols),
        "note": note,
    }


def _numeric_matrix(table, allowed, features, row_indices, max_features=24):
    scored = []
    for fid in features:
        values = [_as_float(table.column(allowed[fid]["ordinal"])[i].as_py()) for i in row_indices]
        arr = np.asarray(values, dtype=float)
        finite = np.isfinite(arr)
        if finite.sum() < max(3, len(row_indices) * 0.05):
            continue
        scored.append((finite.mean(), fid, arr))
    scored.sort(key=lambda x: (-x[0], x[1]))
    picked = scored[:max_features]
    if not picked:
        return [], np.empty((len(row_indices), 0))
    ids = [fid for _, fid, _ in picked]
    mat = np.column_stack([arr for _, _, arr in picked])
    return ids, mat


def _impute_column_mean(mat):
    out = mat.copy()
    for j in range(out.shape[1]):
        col = out[:, j]
        finite = np.isfinite(col)
        if not finite.any():
            out[:, j] = 0.0
            continue
        fill = float(np.nanmean(col[finite]))
        col[~finite] = fill
        out[:, j] = col
    return out


def build_viz(table, allowed, features, label, keys, groups, splits, roles):
    n = len(keys)
    labels = _labels(allowed, features + ([label] if label else []))
    row_indices = [groups[k][0] for k in keys]
    split_of = {}
    for split_name, members in splits.items():
        for k in members:
            split_of[k] = split_name

    missing_rates = sorted(
        [
            {
                "feature": fid,
                "label": labels.get(fid, fid),
                "missing": int(sum(not _present(table.column(allowed[fid]["ordinal"])[groups[k][0]].as_py()) for k in keys)),
                "rate": round(
                    sum(not _present(table.column(allowed[fid]["ordinal"])[groups[k][0]].as_py()) for k in keys) / n,
                    4,
                ),
            }
            for fid in features
        ],
        key=lambda x: (-x["rate"], x["feature"]),
    )

    # Field fill density bands — guides task-ready feature slices (dense / mid / sparse).
    dense_cut, mid_cut = 0.8, 0.4
    density_features = []
    for row in missing_rates:
        fill = round(max(0.0, min(1.0, 1.0 - float(row["rate"]))), 4)
        if fill >= dense_cut:
            band = "dense"
        elif fill >= mid_cut:
            band = "mid"
        else:
            band = "sparse"
        density_features.append(
            {
                "feature": row["feature"],
                "label": row["label"],
                "fill_rate": fill,
                "missing_rate": row["rate"],
                "band": band,
            }
        )
    density_features.sort(key=lambda x: (-x["fill_rate"], x["feature"]))
    band_order = (
        ("dense", f"密 ≥{int(dense_cut * 100)}%"),
        ("mid", f"半密 {int(mid_cut * 100)}–{int(dense_cut * 100)}%"),
        ("sparse", f"稀 <{int(mid_cut * 100)}%"),
    )
    density_bands = []
    for band_id, band_label in band_order:
        members = [f for f in density_features if f["band"] == band_id]
        density_bands.append(
            {
                "id": band_id,
                "label": band_label,
                "count": len(members),
                "mean_fill": round(float(np.mean([m["fill_rate"] for m in members])), 4) if members else 0.0,
            }
        )
    field_density = {
        "thresholds": {"dense": dense_cut, "mid": mid_cut},
        "bands": density_bands,
        "features": density_features,
        "note": "各档数字为字段数：按有效样本填充率分为密/半密/稀，用于判断可训特征切片，不是质量总分。",
    }

    completeness = []
    for k in keys:
        i = groups[k][0]
        observed = sum(_present(table.column(allowed[f]["ordinal"])[i].as_py()) for f in features)
        completeness.append(observed / max(1, len(features)))
    bins = [0, 0.25, 0.5, 0.75, 1.0001]
    bin_labels = ["0–25%", "25–50%", "50–75%", "75–100%"]
    hist = [0] * 4
    for c in completeness:
        for bi in range(4):
            if bins[bi] <= c < bins[bi + 1]:
                hist[bi] += 1
                break
    observation = {
        "mean": round(float(np.mean(completeness)), 4) if completeness else 0.0,
        "bins": [{"label": bin_labels[i], "count": hist[i]} for i in range(4)],
    }

    label_distribution = None
    if label:
        overall = Counter()
        by_split = {s: Counter() for s in splits}
        for k in keys:
            raw = table.column(allowed[label]["ordinal"])[groups[k][0]].as_py()
            key = str(raw) if _present(raw) else "<missing>"
            overall[key] += 1
            by_split[split_of[k]][key] += 1
        top = overall.most_common(12)
        label_distribution = {
            "overall": [{"value": v, "count": c} for v, c in top],
            "by_split": {
                s: [{"value": v, "count": c} for v, c in ctr.most_common(12)]
                for s, ctr in by_split.items()
            },
        }

    feature_ids, mat = _numeric_matrix(table, allowed, features, row_indices)
    correlation = {"features": [], "matrix": [], "top_pairs": [], "note": "仅数值可解析字段；最多 24 列"}
    pca = {"points": [], "explained_variance": [], "features_used": [], "note": "PCA 2D（列均值填补缺失）；非正式嵌入"}
    importance = {
        "method": "none",
        "items": [],
        "note": "非正式 SHAP。正式 SHAP 需模型工厂中的已训练模型。",
    }

    if feature_ids and mat.shape[1] >= 2:
        filled = _impute_column_mean(mat)
        # Correlation
        with np.errstate(invalid="ignore"):
            corr = np.corrcoef(filled, rowvar=False)
        corr = np.nan_to_num(corr, nan=0.0)
        correlation["features"] = [{"id": fid, "label": labels.get(fid, fid)} for fid in feature_ids]
        correlation["matrix"] = [[round(float(corr[i, j]), 3) for j in range(len(feature_ids))] for i in range(len(feature_ids))]
        pairs = []
        for i in range(len(feature_ids)):
            for j in range(i + 1, len(feature_ids)):
                pairs.append({
                    "a": labels.get(feature_ids[i], feature_ids[i]),
                    "b": labels.get(feature_ids[j], feature_ids[j]),
                    "corr": round(float(corr[i, j]), 3),
                })
        pairs.sort(key=lambda p: (-abs(p["corr"]), p["a"], p["b"]))
        correlation["top_pairs"] = pairs[:12]

        # PCA
        centered = filled - filled.mean(axis=0, keepdims=True)
        std = centered.std(axis=0, keepdims=True)
        std[std < 1e-9] = 1.0
        standardized = centered / std
        sample_n = min(len(keys), 2500)
        rng = np.random.default_rng(42)
        sample_idx = np.sort(rng.choice(len(keys), size=sample_n, replace=False)) if len(keys) > sample_n else np.arange(len(keys))
        u, s, vt = np.linalg.svd(standardized[sample_idx], full_matrices=False)
        total = float((s ** 2).sum()) or 1.0
        explained = [round(float((s[i] ** 2) / total), 4) for i in range(min(2, len(s)))]
        coords = u[:, :2] * s[:2]
        pca["explained_variance"] = explained
        pca["features_used"] = [labels.get(fid, fid) for fid in feature_ids]
        pca["points"] = [
            {
                "x": round(float(coords[i, 0]), 4),
                "y": round(float(coords[i, 1]), 4) if coords.shape[1] > 1 else 0.0,
                "split": split_of[keys[int(sample_idx[i])]],
            }
            for i in range(len(sample_idx))
        ]

        # Importance proxy
        train_keys = splits.get("train") or keys
        train_idx = [keys.index(k) for k in train_keys if k in split_of]
        if label and train_idx:
            y_raw = [table.column(allowed[label]["ordinal"])[groups[keys[i]][0]].as_py() for i in train_idx]
            y_num = np.asarray([_as_float(v) for v in y_raw], dtype=float)
            if np.isfinite(y_num).sum() < max(3, len(train_idx) * 0.5):
                # categorical label codes
                codes = {v: i for i, v in enumerate(sorted({str(v) for v in y_raw if _present(v)}))}
                y_num = np.asarray([codes.get(str(v), np.nan) for v in y_raw], dtype=float)
            x_train = filled[train_idx]
            mask = np.isfinite(y_num)
            if mask.sum() >= 3 and x_train.shape[1] > 0:
                x = x_train[mask]
                y = y_num[mask]
                x = (x - x.mean(axis=0)) / np.clip(x.std(axis=0), 1e-9, None)
                y = (y - y.mean()) / (y.std() if y.std() > 1e-9 else 1.0)
                # ridge
                lam = 1.0
                xtx = x.T @ x + lam * np.eye(x.shape[1])
                try:
                    coef = np.linalg.solve(xtx, x.T @ y)
                    scores = np.abs(coef)
                    order = np.argsort(-scores)
                    importance = {
                        "method": "ridge_abs_coef",
                        "items": [
                            {
                                "feature": feature_ids[int(j)],
                                "label": labels.get(feature_ids[int(j)], feature_ids[int(j)]),
                                "score": round(float(scores[int(j)]), 4),
                            }
                            for j in order[:15]
                        ],
                        "note": "线性 Ridge |coef| 近似贡献，非正式 SHAP；正式 SHAP 需模型工厂已训练模型。",
                    }
                except np.linalg.LinAlgError:
                    pass
        if importance["method"] == "none" and feature_ids:
            var = filled.var(axis=0)
            order = np.argsort(-var)
            importance = {
                "method": "variance",
                "items": [
                    {
                        "feature": feature_ids[int(j)],
                        "label": labels.get(feature_ids[int(j)], feature_ids[int(j)]),
                        "score": round(float(var[int(j)]), 4),
                    }
                    for j in order[:15]
                ],
                "note": "无可用标签时用方差作显著性近似，非正式 SHAP。",
            }

    missing_matrix = build_missing_matrix(table, allowed, features, keys, groups)

    return {
        "split_counts": [
            {"split": "train", "count": len(splits.get("train", []))},
            {"split": "validation", "count": len(splits.get("validation", []))},
            {"split": "test", "count": len(splits.get("test", []))},
        ],
        "missing_rates": missing_rates[:20],
        "field_density": field_density,
        "role_counts": [
            {"role": role, "count": count}
            for role, count in sorted(Counter(v["training_role"] for v in roles.values()).items())
        ],
        "label_distribution": label_distribution,
        "observation_completeness": observation,
        "correlation": correlation,
        "pca": pca,
        "importance_proxy": importance,
        "missing_matrix": missing_matrix,
    }
