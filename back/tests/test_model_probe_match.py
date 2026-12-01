from infrastructure.model_gateway.probe import (
    _listed_model_ids,
    _match_served_model,
)


def test_match_exact_and_quantized_alias():
    available = ["Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M"]
    assert _match_served_model(
        "Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M",
        available,
    ) == "Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M"
    assert _match_served_model(
        "Qwen/Qwen2.5-3B-Instruct",
        available,
    ) == "Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M"


def test_reject_wrong_parameter_size():
    available = ["Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M"]
    assert _match_served_model("Qwen/Qwen2.5-8B-Instruct", available) is None


def test_listed_model_ids_from_openai_payload():
    ids = _listed_model_ids({
        "object": "list",
        "data": [
            {"id": "Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M"},
            {"name": "ignored-when-id-present", "id": "bge-m3"},
        ],
    })
    assert ids == [
        "Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M",
        "bge-m3",
    ]
