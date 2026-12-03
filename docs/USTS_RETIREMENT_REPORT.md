# USTS Retirement Report

**Branch:** `refactor/remove-usts`  
**Date:** 2026-12-03  
**Scope:** Retire the USTS rule-based semantic classification stack; keep LLM ontology building as the sole business semantic entry.

## Architecture before vs after

| Layer | Before | After |
| ----- | ------ | ----- |
| Field business meaning | USTS `SemanticClassifier` + fixed `DEFAULT_TYPES` dictionary (and experimental alignment_v2–v52 / LLM reasoner forks) | **LLM ontology builder** (`odge/ontology/llm_builder.py` + `semantic_asset.py` + `table_context.py`) |
| Mapping proposal | Mixed: USTS kind → concept retrieval, plus HEAE / experimental stacks | Reviewed LLM draft mappings; legacy lexical `OntologyAligner` only as metadata-only fallback (no rule classifier) |
| Deterministic governance | GIR / planner / runtime | Unchanged |
| Temporal semantics | `temporal.py` + UI | Unchanged (not folded into LLM this round) |
| Physical typing / profiling | Profiler + physical types | Unchanged |

Principle enforced: **LLM understands → human confirms → Python computes.**

## Deleted files

### USTS core

- `back/odge/semantic/classifier.py`
- `back/odge/semantic/recognizer.py`
- `back/odge/semantic/evidence_fusion.py`
- `back/odge/semantic/unknown_detection.py`
- `back/odge/semantic/name_parser.py`

### Experimental semantic / alignment stacks

- `back/odge/semantic/semantic_document.py`
- `back/odge/semantic/llm_reasoner.py`
- `back/odge/semantic/dual_reasoner.py`
- `back/odge/semantic/context_reasoner.py`
- `back/odge/semantic/context_document.py`
- `back/odge/ontology/alignment_v2.py` … `alignment_v52.py`
- `back/odge/context/features.py`
- `back/odge/context/neighborhood.py`

### Benchmarks (USTS / version comparison)

- `back/benchmarks/compare_*.py`
- `back/benchmarks/run_*.py`
- `back/benchmarks/analyze_deepseek.py`
- `back/benchmarks/context_dataset.py`
- `back/benchmarks/validation_dataset.py`

Retained: `back/benchmarks/evaluation_metrics.py` (generic metrics helpers). Production evaluation remains in `back/odge/evaluation/`.

### Tests removed with retired algorithms

- `test_semantic_evidence_fusion.py`, `test_semantic_uncertainty.py`, `test_semantic_role_evidence.py`
- `test_semantic_profile_attributes.py`, `test_semantic_name_parser.py`
- `test_legacy_semantic_compatibility.py`, `unit/test_semantic_engine.py`
- `test_context_reasoner.py`, `test_dual_reasoner.py`, `test_llm_reasoner.py`

### Frontend orphans

- `front/src/components/common/ConfidenceScore.tsx`
- `front/src/features/semantics/OntologyEditor.tsx` (deprecated re-export)

## Modified files (high level)

| Area | Changes |
| ---- | ------- |
| `type_system.py` | Keep `SemanticType` enum only; remove `USTS_VERSION`, `TypeDefinition`, `DEFAULT_TYPES` |
| `models.py` | Historical `SemanticResult` kept; default version `metadata-only`; add `metadata_only_semantic()` |
| `dimensions.py` | Keep descriptor schema + `describe()` for profile projection; remove USTS framing |
| `alignment.py` / `workflow.py` / `ontology_inspection.py` | Align without classifier; optional stub semantic |
| `cognitive_inspection.py` | Remove dead `profile_support` (USTS candidate evidence) |
| Frontend Cognitive page | LLM `TableOntologyPanel` only; remove HEAE Inspector / USTS panel |
| Rule library | Require table-ontology draft; remove `getAlignment` fallback |
| Evaluation / journey / sidebar | Remove USTS copy; drop learning-factory from primary business journey |
| Tests | Classifier fixtures → metadata-only alignment; add `test_llm_ontology_builder.py` |

## Kept modules and why

| Module | Reason |
| ------ | ------ |
| `SemanticType` enum | Persisted ontology / SIR vocabulary compatibility |
| `SemanticResult` (+ optional `dimensions`) | Historical SIR JSON load compatibility |
| `llm_builder` / `semantic_asset` / `table_context` | Sole business semantic entry |
| `alignment.py` (v1 lexical) | Still used by legacy alignment / governance prepare paths |
| `reasoner_v2` / `cognitive_engine` / `document_v2` | Production HEAE-v2 cognitive API still registered; no USTS classifier |
| `clustering` / `encoder` / context `builder` | Structural context graph, not USTS rules |
| `temporal.py` + Temporal UI | Protected this round |
| Profiling / GIR / assets / quality / lineage | Core product loop |
| `benchmarks/evaluation_metrics.py` + `odge/evaluation/*` | Generic Accuracy / Precision / Recall / F1 helpers |

## Deprecated / narrowed API surface

Still registered but no longer fed by USTS classifier:

| Endpoint | Notes |
| -------- | ----- |
| `GET .../alignment` | Lexical / metadata-only proposals; not rule-classified semantics |
| `POST .../cognitive-v2` (+ review) | HEAE path remains for advanced use; primary UI no longer opens it |
| `GET .../algorithm-evaluation` | Production mapping/review metrics; UI no longer labels USTS |
| `GET .../learning-factory` | Kept under advanced nav; removed from primary journey |
| `POST .../governance-preview` | Still uses v1 prepare with metadata-only semantics |

Primary product path: **table-ontology draft → review → promote / GIR**.

## Frontend adjustments

- Cognitive workspace: LLM ontology only
- Sidebar business nav: drop `learning-factory` from primary list
- Production journey: 5 steps (import → profile → LLM review → GIR → assets)
- Rule library: fail clearly when draft missing
- Removed unused `getAlignment` client and SIR/Alignment types
- Evaluation page: rename USTS labels only

## Historical data compatibility

- Existing ontology JSON with `semantic_type` enum strings still loads
- Historical SIR with `type_system_version: "0.1.0"` and optional `semantic_recognition` still validates via `SemanticResult`
- New stubs write `metadata-only` instead of inventing USTS classifications
- No database schema migration required

## Residual scan

```bash
rg -n -i 'usts|SemanticClassifier|SemanticRecognizer|DEFAULT_TYPES|build_usts_documents' back front
```

Remaining hit:

| Location | Explanation |
| -------- | ----------- |
| `back/app/services/temporal.py` comment | Explicitly states temporal heuristics are **not** USTS |

No production imports of `SemanticClassifier`, `DEFAULT_TYPES`, or `build_usts_documents`.

## Backend tests

```text
cd back && uv run python -m pytest -q
# 152 passed in ~3.8s
```

Includes new Mock-gateway LLM ontology structure tests and existing temporal / table-ontology / GIR / smoke suites.

## Frontend verification

| Check | Result |
| ----- | ------ |
| `npm run typecheck` / `npm run build` | Pass (Vite production build OK) |
| `npm test` | 4 passed |
| `npm run lint` | Blocked: repo has no `eslint.config.*` for ESLint 9 (pre-existing config gap; not introduced by this change) |

## Business closed-loop verification

Automated coverage exercised:

- Startup / business API smoke
- Table ontology draft persistence & promote
- LLM draft validate / merge (mock provider)
- Governance planning, GIR v2, runtime, assets
- Temporal profile unit tests

**Not claimed in this environment:**

- End-to-end UI click-through with a live model API key
- Real `build_table_ontology` call against an external/local LLM

If a model gateway / API key is unavailable, real LLM integration remains a manual follow-up; mock-provider structure tests cover failure modes for empty / invalid model output.

## Open issues / risks

1. Legacy `GET /alignment` and v1 governance prepare still exist as lexical fallbacks — consider migrating callers fully to reviewed LLM drafts in a later pass.
2. HEAE cognitive-v2 API remains for advanced/evaluation use; primary UX no longer surfaces it.
3. Frontend ESLint flat-config missing — fix separately if CI requires `npm run lint`.
4. Folding temporal semantics into the LLM ontology engine is explicitly out of scope for this retirement.

## Net effect

Roughly **8.5k+ lines removed**. Formal business semantics no longer depend on USTS fixed rules; ODGE’s semantic core is LLM ontology construction with human review and deterministic Python governance.
