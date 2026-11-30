"""ODGE 2.0 小型真实 API 冒烟评测。只发送内置合成元数据。
运行: uv run python -m benchmarks.run_v2 --allow-api
"""
import argparse
import json
import tempfile
import time
from pathlib import Path

from infrastructure.model_gateway.configuration import load_models_config
from infrastructure.model_gateway.gateway import ModelGateway, DataClassification
from infrastructure.model_gateway.cache import ModelCache
from infrastructure.vectorstore.qdrant_hybrid import QdrantHybridStore, IndexScope
from odge.ontology.concepts import OntologySnapshot
from odge.retrieval.hybrid_pipeline import HybridRetrievalPipeline, ConceptDocument
from odge.semantic.document_v2 import FieldDocument
from odge.engine.cognitive_engine import CognitiveEngine

def run():
    config = load_models_config()
    # 仅此固定合成评测入口临时启用，不修改全局配置。
    config = config.model_copy(update={"security": config.security.model_copy(update={"external_api_enabled": True})})
    snapshot = OntologySnapshot.model_validate({"ontology_id":"synthetic","version":"1","concepts":[
        {"concept_id":"patient","label":"患者编号","aliases":["patient_id","PAT_NO"],"semantic_type":"person_identifier","physical_types":["string"]},
        {"concept_id":"admission","label":"入院时间","aliases":["admission_time"],"semantic_type":"admission_time","physical_types":["string"]}]})
    cases = [("PAT_NO","patient"),("admission_time","admission"),("warehouse_color",None)]
    scope = IndexScope(project_id="synthetic-bench",ontology_id="synthetic",ontology_version="1",index_revision="1")
    started = time.perf_counter()
    rows = []
    with tempfile.TemporaryDirectory() as tmp, ModelGateway(config, classification=DataClassification.SYNTHETIC,
        cache=ModelCache(Path(tmp)/"cache.db"),cache_scope="synthetic-bench") as gateway, QdrantHybridStore() as store:
        pipeline = HybridRetrievalPipeline(gateway,store)
        pipeline.build_index(scope,[ConceptDocument(concept_id=c.concept_id,document=c.label+" "+" ".join(c.aliases)) for c in snapshot.concepts])
        engine = CognitiveEngine(pipeline)
        for i,(name,expected) in enumerate(cases):
            field = FieldDocument(field_id=f"f{i}",name=name,physical_type="string",initial_semantic="unknown")
            result = engine.inspect(scope=scope,snapshot=snapshot,snapshot_id="synthetic",field=field)
            rows.append({"field":name,"expected":expected,"actual":result.decision.concept_id,"status":result.decision.status})
        # 重复首个字段，验证实际缓存命中。
        engine.inspect(scope=scope,snapshot=snapshot,snapshot_id="synthetic",
            field=FieldDocument(field_id="f0",name=cases[0][0],physical_type="string",initial_semantic="unknown"))
        report = {"cases":rows,"correct":sum(x["expected"]==x["actual"] for x in rows),
            "total":len(rows),"cache_hits":gateway.cache_hits,"cache_misses":gateway.cache_misses,
            "usage":gateway.usage_report(),"elapsed_seconds":time.perf_counter()-started}
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-api",action="store_true",help="Explicitly allow paid API calls for built-in synthetic cases")
    args = parser.parse_args()
    if not args.allow_api:
        parser.error("Explicit --allow-api required")
    print(json.dumps(run(),ensure_ascii=False,indent=2))
