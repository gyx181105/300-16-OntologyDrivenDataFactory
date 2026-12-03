from pathlib import Path

from infrastructure.model_gateway.usage_ledger import (
    configure,
    record_usage,
    summarize_usage,
)


def test_record_and_summarize(tmp_path: Path):
    db = tmp_path / "usage.db"
    configure(db)

    record_usage(
        provider="deepseek",
        slot="semantic_llm",
        model="deepseek-chat",
        endpoint="chat/completions",
        prompt_tokens=120,
        completion_tokens=40,
        total_tokens=160,
        elapsed_ms=321.5,
    )
    record_usage(
        provider="siliconflow",
        slot="embedding",
        model="BAAI/bge-m3",
        endpoint="embeddings",
        prompt_tokens=16,
        completion_tokens=0,
        total_tokens=16,
        elapsed_ms=55.0,
    )

    summary = summarize_usage(limit=10)
    assert summary["totals"]["calls"] == 2
    assert summary["totals"]["prompt_tokens"] == 136
    assert summary["totals"]["completion_tokens"] == 40
    assert summary["totals"]["total_tokens"] == 176
    assert len(summary["by_slot"]) == 2
    assert summary["by_slot"][0]["slot"] in {"semantic_llm", "embedding"}
    assert len(summary["recent"]) == 2
    assert summary["recent"][0]["model"] in {"deepseek-chat", "BAAI/bge-m3"}
