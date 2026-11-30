"""固定154字段评估；只使用仓库内置合成数据，不接收外部数据路径。"""
import argparse
import hashlib
import json
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

from benchmarks.validation_dataset import build_validation_cases, dataset_summary
from infrastructure.model_gateway.configuration import load_models_config
from infrastructure.model_gateway.gateway import ModelGateway, DataClassification
from infrastructure.model_gateway.cache import ModelCache
from infrastructure.vectorstore.qdrant_hybrid import QdrantHybridStore, IndexScope
from odge.ontology.concepts import OntologySnapshot
from odge.retrieval.hybrid_pipeline import HybridRetrievalPipeline, ConceptDocument
from odge.semantic.document_v2 import FieldDocument
from odge.semantic.classifier import SemanticClassifier
from odge.profiling.profiler import profile_fields
from odge.engine.cognitive_engine import CognitiveEngine
from odge.evaluation.metrics import EvaluationRow, evaluate

class ObservedPipeline(HybridRetrievalPipeline):
    """记录实际精排输出；不将精排截断列表冒充召回阶段列表。"""
    def retrieve(self, *args, **kwargs):
        hits = super().retrieve(*args, **kwargs)
        self.last_hits = tuple(x.concept_id for x in sorted(hits, key=lambda x: x.final_rank))
        return hits

def run(*, allow_api=False, reasoning=True):
    cases = build_validation_cases()
    summary = dataset_summary(cases)
    if (summary["total_fields"], summary["positive_fields"], summary["negative_fields"]) != (154,84,70):
        raise ValueError("Unexpected benchmark composition")
    digest = hashlib.sha256(json.dumps(cases,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    ontology_bytes = (Path(__file__).resolve().parents[1]/"examples/medical-ontology.json").read_bytes()
    snapshot = OntologySnapshot.model_validate_json(ontology_bytes)
    config = load_models_config()
    if not config.security.synthetic_benchmark_allowed:
        raise PermissionError("Synthetic benchmark disabled")
    config = config.model_copy(update={"security":config.security.model_copy(update={"external_api_enabled":allow_api})})
    scope = IndexScope(project_id="synthetic-bench-154",ontology_id=snapshot.ontology_id,
                       ontology_version=snapshot.version,index_revision="1")
    started = time.perf_counter()
    # 标准答案不进入画像、语义文档、检索索引或可信记忆。
    profile = profile_fields([c[0] for c in cases],[[c[1] for c in cases]])
    classifier = SemanticClassifier()
    rows = []
    details = []
    with tempfile.TemporaryDirectory() as tmp, ModelGateway(config,classification=DataClassification.SYNTHETIC,
        cache=ModelCache(Path(tmp)/"cache.db"),cache_scope="synthetic-bench-154") as gateway, QdrantHybridStore() as store:
        pipeline = ObservedPipeline(gateway,store)
        index_started = time.perf_counter()
        pipeline.build_index(scope,[ConceptDocument(concept_id=c.concept_id,document=c.label+" "+" ".join(c.aliases)) for c in snapshot.concepts])
        index_seconds = time.perf_counter()-index_started
        engine = CognitiveEngine(pipeline)
        for f,case in zip(profile.fields,cases,strict=True):
            field = FieldDocument(field_id=f"f{f.ordinal}",name=f.name,physical_type=f.inferred_type,
                                  initial_semantic=classifier.recognize(f).kind)
            tick = time.perf_counter()
            result = engine.inspect(scope=scope,snapshot=snapshot,snapshot_id=digest,field=field,
                                    reasoning_enabled=reasoning)
            violations = sum(len(c.violations) for c in result.candidates if c.concept_id == result.decision.concept_id)
            row = EvaluationRow(field.field_id,case[2],case[3],result.semantic_type,result.decision.concept_id,
                                pipeline.last_hits,violations)
            rows.append(row)
            details.append({**asdict(row),"field":f.name,"physical_type":f.inferred_type,
                            "status":result.decision.status,"reason":result.decision.reason,
                            "elapsed_seconds":time.perf_counter()-tick})
        usage = gateway.usage_report()
        hits, misses = gateway.cache_hits,gateway.cache_misses
    metrics = evaluate(rows)
    # 当前观测的是精排后的候选列表，不是混合召回的完整列表。
    metrics["reranked_recall_at_k"] = metrics.pop("recall_at_k")
    metrics["reranked_mrr"] = metrics.pop("mrr")
    for error in metrics["errors"]:
        error["reasons"] = ["reranked_candidate_miss" if x=="retrieval_miss" else x for x in error["reasons"]]
    if "retrieval_miss" in metrics["error_counts"]:
        metrics["error_counts"]["reranked_candidate_miss"] = metrics["error_counts"].pop("retrieval_miss")
    return {"benchmark":summary,"dataset_sha256":digest,"ontology_sha256":hashlib.sha256(ontology_bytes).hexdigest(),
            "ontology_id":snapshot.ontology_id,"ontology_version":snapshot.version,"reasoning_enabled":reasoning,
            "models":{slot:{"provider":getattr(config,slot).provider,"model":getattr(config,slot).model}
                      for slot in ("embedding","reranker","semantic_llm","expert_llm")},
            "metrics":metrics,"cases":details,"usage":usage,"cache_hits":hits,"cache_misses":misses,
            "index_seconds":index_seconds,"elapsed_seconds":time.perf_counter()-started,
            "scope":"field metadata, local profiling, hybrid retrieval, reranking, optional reasoning, HEAE; no reviewed memory or FCG"}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-api",action="store_true",help="Allow paid API calls for built-in synthetic fields")
    parser.add_argument("--no-reasoning",action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(allow_api=args.allow_api,reasoning=not args.no_reasoning),ensure_ascii=False,indent=2))
