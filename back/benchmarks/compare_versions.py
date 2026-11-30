"""Synthetic development set, not an independent clinical validation set."""
import json
from pathlib import Path
from benchmarks.run_baseline import CASES
from odge.profiling.profiler import profile_fields
from odge.semantic.classifier import SemanticClassifier
from odge.ontology.concepts import OntologySnapshot
from odge.ontology.alignment import OntologyAligner
from odge.ontology.alignment_v2 import OntologyAlignerV2
from odge.matching.retriever import ConceptRetriever
from odge.context.builder import build_graph
from odge.context.features import context_features

EXTRA=[
 ("PatientNumber","P100","person_identifier","medical.patient_id"),
 ("PAT_NUM","P101","person_identifier","medical.patient_id"),
 ("患者编号","P102","person_identifier","medical.patient_id"),
 ("AFP_VALUE","21.5","lab_measurement","medical.afp"),
 ("甲胎蛋白","15.5","lab_measurement","medical.afp"),
 ("admissionDate","2026-01-01","admission_time","medical.admission"),
 ("入院时间","2026-02-01","admission_time","medical.admission"),
 ("invoice_no","INV100","identifier",None),
 ("doctor_no","D100","identifier",None),
 ("opaque_note","abc","unknown",None),
 ("patient_id_backup","P200","person_identifier","medical.patient_id"),
 ("afp_text","not measured","lab_measurement",None),
]

def evaluate(cases,aligner):
    profile=profile_fields([c[0] for c in cases],[[c[1] for c in cases]])
    classifier=SemanticClassifier()
    first={f.ordinal:classifier.recognize(f) for f in profile.fields}
    context=context_features(build_graph(profile),first)
    rows=[]
    for f,c in zip(profile.fields,cases,strict=True):
        semantic=classifier.recognize(f,context=context.get(f.ordinal))
        sir=aligner.align(f,semantic,field_id=f"f{f.ordinal}",source_id="synthetic",table_id="compare",snapshot_id="compare",profile_ref="synthetic")
        rows.append({"field":c[0],"expected_semantic":c[2],"semantic":sir.semantic_type,"expected_concept":c[3],
            "concept":sir.proposed_concept_id,"status":sir.status,"candidates":[x.model_dump(mode="json") for x in sir.concept_candidates]})
    positive=[r for r in rows if r["expected_concept"] is not None]
    negative=[r for r in rows if r["expected_concept"] is None]
    def safe_div(n,d):
        return None if d==0 else n/d
    return {"case_count":len(rows),"semantic_accuracy":safe_div(sum(r["semantic"]==r["expected_semantic"] for r in rows),len(rows)),
        "mapping_accuracy":safe_div(sum(r["concept"]==r["expected_concept"] for r in positive),len(positive)),
        "recall_at_5":safe_div(sum(any(c["concept_id"]==r["expected_concept"] and not c["violations"] for c in r["candidates"]) for r in positive),len(positive)),
        "negative_false_mapping_rate":safe_div(sum(r["concept"] is not None for r in negative),len(negative)),"cases":rows}

def main():
    snapshot=OntologySnapshot.model_validate_json((Path(__file__).resolve().parents[1]/"examples/medical-ontology.json").read_bytes())
    cases=CASES+EXTRA
    print(json.dumps({"synthetic":True,"split":"development","v1":evaluate(cases,OntologyAligner(ConceptRetriever(snapshot))),"v2":evaluate(cases,OntologyAlignerV2(snapshot))},ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
