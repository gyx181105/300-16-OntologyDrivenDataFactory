# ODGE Semantic Core (post-USTS)

```text
Raw data + user materials + domain notes
        │
        ▼
Data perception
  field extract · samples · physical types · stats
        │
        ▼
LLM semantic understanding  ← sole business semantic entry
  concepts · relations · rules · field mappings
        │
        ▼
Human review & mapping confirmation
        │
        ▼
Python deterministic governance
  transform · clean · standardize · temporal · quality
        │
        ▼
High-quality dataset export
```

- **Do:** use `odge/ontology/llm_builder.py` for field business meaning.
- **Do not:** reintroduce fixed semantic type dictionaries as a production classifier.
- **Keep:** physical typing, profiling, temporal review UI, GIR execution, lineage/quality.
- **Compatibility:** `SemanticType` enum and historical `SemanticResult` payloads may remain for stored ontology/SIR JSON only.
