import pytest
from helpers import build, client

from python_to_rust import models
from python_to_rust.models import ModelSpec
from python_to_rust.porter import port

# --- max_tokens vs max_completion_tokens ---------------------------------------


def test_default_specs_max_tokens_param():
    by_id = {s.id: s for s in models.DEFAULT_SPECS}
    assert by_id["gpt-6.1-sol"].max_tokens_param == "max_completion_tokens"
    assert by_id["grok-4"].max_tokens_param == "max_tokens"
    assert by_id["openai/gpt-oss-120b"].max_tokens_param == "max_tokens"
    assert ModelSpec(id="m", provider="p").max_tokens_param == "max_tokens"


@pytest.mark.parametrize(
    ("model_id", "sent", "not_sent"),
    [
        ("gpt-6.1-sol", "max_completion_tokens", "max_tokens"),
        ("grok-4", "max_tokens", "max_completion_tokens"),
        ("openai/gpt-oss-120b", "max_tokens", "max_completion_tokens"),
    ],
)
def test_port_sends_each_models_token_limit_parameter(
    model_id, sent, not_sent, tmp_path, monkeypatch
):
    c = client()
    rt = build(tmp_path, monkeypatch, openai=c, grok=c, groq=c)
    assert port(rt, model_id, "x = 1").status == "ok"
    (call,) = c.calls
    assert call[sent] == 8192
    assert not_sent not in call
