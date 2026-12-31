from python_to_rust import models
from python_to_rust.models import ModelSpec


def test_default_specs_reasoning_effort():
    by_id = {s.id: s for s in models.DEFAULT_SPECS}
    assert list(by_id) == ["gpt-6.1-sol", "grok-4", "openai/gpt-oss-120b"]
    assert by_id["gpt-6.1-sol"].reasoning_effort == "high"
    assert by_id["grok-4"].reasoning_effort is None
    assert by_id["openai/gpt-oss-120b"].reasoning_effort is None


# --- max_tokens vs max_completion_tokens ---------------------------------------


def test_default_specs_max_tokens_param():
    by_id = {s.id: s for s in models.DEFAULT_SPECS}
    assert by_id["gpt-6.1-sol"].max_tokens_param == "max_completion_tokens"
    assert by_id["grok-4"].max_tokens_param == "max_tokens"
    assert by_id["openai/gpt-oss-120b"].max_tokens_param == "max_tokens"
    assert ModelSpec(id="m", provider="p").max_tokens_param == "max_tokens"
