# Benchmarks

USTS / experimental alignment version-comparison runners were removed in the USTS retirement.

- Keep generic metric helpers in `evaluation_metrics.py` when useful.
- Production evaluation lives under `odge/evaluation/` and the `algorithm-evaluation` API.
- Large field-scale fixtures (154 / 1540 / 15400), if present under `data/` or fixtures, may be reused for future LLM ontology evaluation without reintroducing the rule classifier.
