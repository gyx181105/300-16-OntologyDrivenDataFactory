"""Run from back: uv run python -m benchmarks.run_baseline --width 154."""
import argparse
import json
import time
import tracemalloc
from pathlib import Path
from odge.profiling.profiler import profile_fields
from odge.semantic.classifier import SemanticClassifier
from odge.ontology.concepts import OntologySnapshot
from odge.ontology.alignment import OntologyAligner
from odge.matching.retriever import ConceptRetriever
from odge.context.builder import build_graph
from odge.context.features import context_features

CASES = [
    ("patient_id","P001","person_identifier","medical.patient_id"),
    ("PAT_NO","P002","person_identifier","medical.patient_id"),
    ("afp","12.5","lab_measurement","medical.afp"),
    ("AFP_VAL","35.2","lab_measurement","medical.afp"),
    ("admission_time","2026-01-01","admission_time","medical.admission"),
    ("RY_RQ","2026-02-01","admission_time","medical.admission"),
    ("opaque_xyz","abc","unknown",None),
]

def evaluate():
    snapshot = OntologySnapshot.model_validate_json((Path(__file__).resolve().parents[1]/"examples/medical-ontology.json").read_bytes())
    profile = profile_fields([c[0] for c in CASES],[[c[1] for c in CASES]])
    classifier = SemanticClassifier()
    first = {f.ordinal:classifier.recognize(f) for f in profile.fields}
    context = context_features(build_graph(profile),first)
    aligner = OntologyAligner(ConceptRetriever(snapshot))
    rows = []
    for field,case in zip(profile.fields,CASES,strict=True):
        semantic = classifier.recognize(field,context=context.get(field.ordinal))
        sir = aligner.align(field,semantic,field_id=f"f{field.ordinal}",source_id="synthetic",table_id="baseline",snapshot_id="baseline",profile_ref="synthetic")
        rows.append({"field":case[0],"expected_semantic":case[2],"semantic":semantic.kind,
                     "expected_concept":case[3],"concept":sir.proposed_concept_id,
                     "candidate_ids":[c.concept_id for c in sir.concept_candidates if not c.violations],
                     "review_required":sir.review_required})
    mapped = [r for r in rows if r["expected_concept"] is not None]
    return {"case_count":len(rows),"semantic_accuracy":sum(r["semantic"]==r["expected_semantic"] for r in rows)/len(rows),
            "mapping_accuracy":sum(r["concept"]==r["expected_concept"] for r in mapped)/len(mapped),
            "recall_at_5":sum(r["expected_concept"] in r["candidate_ids"] for r in mapped)/len(mapped),
            "review_rate":sum(r["review_required"] for r in rows)/len(rows),"cases":rows}

def stress(width):
    names = [f"synthetic_field_{i:05d}" for i in range(width)]
    tracemalloc.start()
    started = time.perf_counter()
    profile = profile_fields(names,([str(i%10)]*width for i in range(10)))
    profiled = time.perf_counter()
    classifier = SemanticClassifier()
    first = {f.ordinal:classifier.recognize(f) for f in profile.fields}
    graph = build_graph(profile)
    context = context_features(graph,first)
    results = [classifier.recognize(f,context=context.get(f.ordinal)) for f in profile.fields]
    elapsed = time.perf_counter()-started
    _,peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"width":width,"rows":10,"profile_seconds":profiled-started,"total_seconds":elapsed,
            "python_peak_bytes":peak,"fields_per_second":width/elapsed,"result_count":len(results),
            "scope":"profiling, context graph, rule semantic recognition; excludes model calls and persistence"}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--width",type=int,choices=[154,1540,15400],default=154)
    args=parser.parse_args()
    print(json.dumps({"synthetic":True,"baseline":evaluate(),"stress":stress(args.width)},ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
