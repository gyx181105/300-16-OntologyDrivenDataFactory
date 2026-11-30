"""治理质量统计：行通过率与规则失败率，不把通过率等同于准确性。"""
from odge.runtime.models import ExecutionResult

def quality_report(result: ExecutionResult) -> dict:
    passed = result.processed.num_rows
    rejected = result.quarantine.num_rows
    total = passed + rejected
    failures = set()
    rules = []
    seen = set()
    for outcome in result.outcomes:
        ids = set(outcome.failed_rows)
        if outcome.rule_id in seen or any(i < 0 or i >= total for i in ids):
            raise ValueError("Invalid rule outcome")
        seen.add(outcome.rule_id)
        failures.update(ids)
        rules.append({"node_id":outcome.rule_id,"failed_rows":len(ids),
                      "failure_ratio":len(ids)/total if total else None})
    if len(failures) != rejected:
        raise ValueError("Quarantine count mismatch")
    return {"total_rows":total,"passed_rows":passed,"rejected_rows":rejected,
            "pass_ratio":passed/total if total else None,"rules":rules}
