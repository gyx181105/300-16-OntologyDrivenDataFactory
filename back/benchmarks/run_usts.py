"""独立语义评估，不调用模型、不评估本体映射。
输入 JSON 数组，每项包含 id、name、values、expected_semantic。
仅使用合成或获授权的本地测试数据；报告不输出样本值。
运行：uv run python -m benchmarks.run_usts cases.json
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from collections import Counter
from time import perf_counter
from odge.profiling.profiler import profile_fields
from odge.semantic.classifier import SemanticClassifier
from odge.semantic.type_system import SemanticType
from odge.evaluation.metrics import EvaluationRow, evaluate, ratio

def run(cases):
    if not isinstance(cases,list) or not cases:
        raise ValueError("Expected nonempty case list")
    classifier=SemanticClassifier()
    rows=[]
    statuses=Counter()
    predictions=[]
    started=perf_counter()
    for case in cases:
        expected=SemanticType(case["expected_semantic"])
        values=case["values"]
        if not isinstance(values,list) or len(values)>10000:
            raise ValueError("Expected bounded sample list")
        profile=profile_fields([case["name"]],[[v] for v in values]).fields[0]
        result=classifier.recognize(profile)
        status=result.uncertainty.status if result.uncertainty else "unrecorded"
        statuses[status]+=1
        rows.append(EvaluationRow(str(case["id"]),expected,None,result.kind,None))
        predictions.append({"id":str(case["id"]),"expected":expected,
            "predicted":result.kind,"status":status})
    metrics=evaluate(rows)
    resolved=[r for r in predictions if r["predicted"]!="unknown"]
    return {"total":len(rows),"accuracy":metrics["semantic_accuracy"],
        "macro_f1":metrics["semantic_macro_f1"],"per_class":metrics["semantic_per_class"],
        "coverage":ratio(len(resolved),len(rows)),
        "resolved_accuracy":ratio(sum(r["expected"]==r["predicted"] for r in resolved),len(resolved)),
        "status_counts":dict(statuses),"elapsed_seconds":perf_counter()-started,
        "predictions":predictions}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases",type=Path)
    args=parser.parse_args()
    raw=args.cases.read_bytes()
    report=run(json.loads(raw))
    report["cases_sha256"]=hashlib.sha256(raw).hexdigest()
    try:
        report["git_revision"]=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
        report["working_tree_dirty"]=bool(subprocess.check_output(["git","status","--porcelain"],text=True).strip())
    except (OSError,subprocess.CalledProcessError):
        report["git_revision"]=None
        report["working_tree_dirty"]=None
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
