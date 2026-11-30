from odge.evaluation.telemetry import delta, aggregate

def test_reused_gateway_counter_delta():
    before={"slots":{"embedding":{"calls":120,"failed":2,"cache_hits":10,"elapsed_seconds":4.0}},
        "http":[{"slot":"semantic_llm","provider":"ollama","requests":8,"prompt_tokens":100}]}
    after={"slots":{"embedding":{"calls":135,"failed":3,"cache_hits":12,"elapsed_seconds":5.0}},
        "http":[{"slot":"semantic_llm","provider":"ollama","requests":10,"prompt_tokens":130}]}
    batch=delta(before,after)
    assert batch["slots"]["embedding"]=={"calls":15,"failed":1,"cache_hits":2,"elapsed_seconds":1.0}
    assert batch["http"][0]["requests"]==2
    assert batch["http"][0]["prompt_tokens"]==30
    summary=aggregate([batch,batch])
    assert summary["slots"]["embedding"]["calls"]==30
    assert summary["http"][0]["prompt_tokens"]==60
    assert summary["api_cost"] is None

def test_missing_telemetry_not_measured_zero():
    summary=aggregate([])
    assert summary["observed_batches"]==0
    assert summary["slots"]=={}
    assert summary["api_cost"] is None
