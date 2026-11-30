"""业务数据默认仅本地推理，绝不将字段或样本发送到云端。"""
import time
import hashlib
import json
import atexit
from datetime import datetime, timezone
from odge.evaluation.telemetry import delta
from odge.retrieval.index_manager import IndexManager
from odge.context.builder import build_graph
from odge.context.features import context_features
from odge.evidence.contracts import Evidence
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
_gateway = None
_config_key = None

def close_runtime():
    global _gateway, _config_key
    if _gateway is not None:
        _gateway.close()
    _gateway = None
    _config_key = None

atexit.register(close_runtime)

def runtime(config):
    global _gateway, _config_key
    key = config.model_dump_json()
    reused = _gateway is not None and key == _config_key
    if not reused:
        close_runtime()
        _gateway = ModelGateway(config,classification=DataClassification.INTERNAL)
        _config_key = key
    return _gateway, reused

def index_revision(snapshot, config):
    payload = [snapshot.model_dump(mode='json'),config.embedding.model_dump(mode='json'),'document-v1']
    return hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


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
        profile_elapsed=time.perf_counter()-started
        context_started=time.perf_counter()
        selected=profile.fields[offset:offset+limit]
        scope=IndexScope(project_id=project_id,ontology_id=snapshot.ontology_id,
            ontology_version=snapshot.version,index_revision=index_revision(snapshot,config))
        classifier=SemanticClassifier()
        first={f.ordinal:classifier.recognize(f) for f in profile.fields}
        context=context_features(build_graph(profile),first)
        context_elapsed=time.perf_counter()-context_started
        gateway,reused=runtime(config)
        before=gateway.observation_snapshot()
        index_started=time.perf_counter()
        index_root=root.parent/"indexes"/"heae-v2"
        manager=IndexManager(index_root/"manifests")
        with QdrantHybridStore(path=index_root/"vectors") as store:
            pipeline=HybridRetrievalPipeline(gateway,store,manager)
            index_hit=manager.path(scope).exists()
            if not index_hit:
                # 清除上次未完成发布的同版本向量。
                from qdrant_client import models
                store.client.delete(collection_name=store.collection,
                    points_selector=models.FilterSelector(filter=store._scope_filter(scope)),wait=True)
                pipeline.build_index(scope,[ConceptDocument(concept_id=c.concept_id,
                    document=c.label+" "+" ".join(c.aliases)) for c in snapshot.concepts])
            index_elapsed=time.perf_counter()-index_started
            engine=CognitiveEngine(pipeline)
            fields=[]
            for f in selected:
                field_started=time.perf_counter()
                recognized=classifier.recognize(f,context=context.get(f.ordinal))
                field=FieldDocument(field_id=f"f{f.ordinal}",name=f.name,
                    physical_type=f.inferred_type,initial_semantic=recognized.kind)
                result=engine.inspect(scope=scope,snapshot=snapshot,snapshot_id=dataset.id,
                    field=field,reviewed_records=records,reasoning_enabled=reasoning,semantic_recognition=recognized,profile_evidence=profile_support(snapshot,f,recognized,context.get(f.ordinal,{})))
                fields.append({"name":f.name,"sir":result,"elapsed_seconds":time.perf_counter()-field_started})
            telemetry=delta(before,gateway.observation_snapshot())
            telemetry["stages"]={"profiling":profile_elapsed,"context":context_elapsed,"index":index_elapsed,
                "fields":sum(f["elapsed_seconds"] for f in fields)}
            telemetry["models"]={slot:{"provider":getattr(config,slot).provider,"model":getattr(config,slot).model}
                for slot in ("embedding","reranker","semantic_llm","expert_llm")}
            telemetry["snapshot"]={"recorded_at":datetime.now(timezone.utc).isoformat(),
                "dataset_id":dataset.id,"input_hash":dataset.content_hash,
                "ontology_id":snapshot.ontology_id,"ontology_version":snapshot.version,
                "index_revision":scope.index_revision,"reasoning_enabled":reasoning,
                "runtime_reused":reused,"index_reused":index_hit,
                "configuration_hash":hashlib.sha256(json.dumps({
                    slot:getattr(config,slot).model_dump(mode="json",exclude={"api_key","api_key_env","base_url"})
                    for slot in ("embedding","reranker","semantic_llm","expert_llm")
                },sort_keys=True).encode()).hexdigest()}
            return {"telemetry":telemetry,"fields":fields,"offset":offset,"total":len(profile.fields),
                "reasoning_enabled":reasoning,"mode":"local_only","elapsed_seconds":time.perf_counter()-started,
                "index_reused":index_hit,"runtime_reused":reused,"usage":gateway.usage_report()}
    except Exception:
        close_runtime()
        raise
    finally:
        _lock.release()


def profile_support(snapshot, field, recognized, context):
    """仅使用非词法画像信号，避免把名称匹配重复算作独立证据。"""
    if recognized.kind == "unknown":
        return []
    candidate=next((x for x in recognized.candidates if x.kind==recognized.kind),None)
    if candidate is None:
        return []
    pattern=candidate.evidence.get("effective_pattern",0)
    physical=candidate.evidence.get("physical",0)
    output=[]
    for concept in snapshot.concepts:
        if concept.semantic_type != recognized.kind:
            continue
        if pattern >= .95 and physical == 1:
            output.append(Evidence(concept_id=concept.concept_id,channel="profile",
                support=pattern,source="effective_pattern_and_physical"))
        # 同名上下文依赖词法信号，暂不作为独立仲裁支持。
    return output
