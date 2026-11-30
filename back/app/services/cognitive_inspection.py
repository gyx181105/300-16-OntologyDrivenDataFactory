"""业务数据默认仅本地推理，绝不将字段或样本发送到云端。"""
import time
from threading import Lock
from infrastructure.model_gateway.configuration import load_models_config
from infrastructure.model_gateway.gateway import ModelGateway, DataClassification
from infrastructure.vectorstore.qdrant_hybrid import QdrantHybridStore, IndexScope
from odge.retrieval.hybrid_pipeline import HybridRetrievalPipeline, ConceptDocument
from odge.engine.cognitive_engine import CognitiveEngine
from odge.semantic.document_v2 import FieldDocument
from odge.semantic.classifier import SemanticClassifier
from app.services.inspection import inspect_snapshot

_lock = Lock()

def local_policy(config):
    if not config.local_inference.enabled or config.embedding.provider not in {"local","ollama"} or config.reranker.provider != "local":
        raise PermissionError("Local embedding and reranker required")
    return all(getattr(config,slot).provider in {"ollama","llama_cpp","vllm"}
               for slot in ("semantic_llm","expert_llm"))

def inspect_cognitive(root,dataset,snapshot,project_id,records,offset,limit):
    if not _lock.acquire(blocking=False):
        raise BlockingIOError("Cognitive engine busy")
    try:
        config=load_models_config()
        reasoning=local_policy(config)
        if not 1 <= len(snapshot.concepts) <= 2000:
            raise ValueError("Ontology index budget exceeded")
        started=time.perf_counter()
        profile=inspect_snapshot(root,dataset)
        selected=profile.fields[offset:offset+limit]
        scope=IndexScope(project_id=project_id,ontology_id=snapshot.ontology_id,
            ontology_version=snapshot.version,index_revision="request-local")
        classifier=SemanticClassifier()
        with ModelGateway(config,classification=DataClassification.INTERNAL) as gateway, QdrantHybridStore() as store:
            pipeline=HybridRetrievalPipeline(gateway,store)
            pipeline.build_index(scope,[ConceptDocument(concept_id=c.concept_id,
                document=c.label+" "+" ".join(c.aliases)) for c in snapshot.concepts])
            engine=CognitiveEngine(pipeline)
            fields=[]
            for f in selected:
                field=FieldDocument(field_id=f"f{f.ordinal}",name=f.name,
                    physical_type=f.inferred_type,initial_semantic=classifier.recognize(f).kind)
                result=engine.inspect(scope=scope,snapshot=snapshot,snapshot_id=dataset.id,
                    field=field,reviewed_records=records,reasoning_enabled=reasoning)
                fields.append({"name":f.name,"sir":result})
            return {"fields":fields,"offset":offset,"total":len(profile.fields),
                "reasoning_enabled":reasoning,"mode":"local_only","elapsed_seconds":time.perf_counter()-started,
                "usage":gateway.usage_report()}
    finally:
        _lock.release()
