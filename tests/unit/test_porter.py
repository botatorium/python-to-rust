from pathlib import Path
from types import SimpleNamespace

import pytest
from helpers import build, client, runtime_with

from python_to_rust.models import ModelSpec
from python_to_rust.porter import _interpret_reply, messages_for, port, user_prompt_for
from python_to_rust.results import PortResult
from python_to_rust.toolchain import Toolchain


def test_port_ok_strips_fence_and_sends_expected_kwargs():
    c = client(content="```rust\nfn main() {}\n```")
    spec = ModelSpec(
        id="m", provider="p", reasoning_effort="high", timeout_s=7.5, max_tokens=99
    )
    res = port(runtime_with(c, spec), "m", "print(1)")
    assert res == PortResult(status="ok", code="fn main() {}", finish_reason="stop")
    (call,) = c.calls
    assert call["model"] == "m"
    assert call["timeout"] == 7.5
    assert call["max_tokens"] == 99
    assert call["reasoning_effort"] == "high"
    assert call["messages"][-1]["content"].count("print(1)") == 1


def test_port_omits_reasoning_effort_when_none():
    c = client()
    port(runtime_with(c), "m", "x = 1")
    assert "reasoning_effort" not in c.calls[0]
    assert c.calls[0]["timeout"] == 120.0
    assert c.calls[0]["max_tokens"] == 8192


def test_gpt_oss_never_sent_reasoning_effort(tmp_path, monkeypatch):
    c = client()
    rt = build(tmp_path, monkeypatch, openai=None, grok=None, groq=c)
    port(rt, "openai/gpt-oss-120b", "x = 1")
    assert "reasoning_effort" not in c.calls[0]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("fn main() {}", "fn main() {}"),
        ("  fn main() {}\n\n", "fn main() {}"),
        ("```rust\nfn main() {}\n```", "fn main() {}"),
        ("```rs\nfn main() {}\n```\n", "fn main() {}"),
        ("```\nfn main() {}\n```", "fn main() {}"),
        ("Here you go:\n```rust\nfn main() {}\n```\nEnjoy.", "fn main() {}"),
        ("```rust\nfn main() {}", "fn main() {}"),
        ('```rust\nlet a = "x";\nlet b = 1;\n```', 'let a = "x";\nlet b = 1;'),
    ],
)
def test_port_fence_stripping(raw, expected):
    res = port(runtime_with(client(content=raw)), "m", "x")
    assert (res.status, res.code) == ("ok", expected)


def test_port_truncated_on_length_even_with_partial_content():
    res = port(
        runtime_with(client(content="fn main() {", finish_reason="length")), "m", "x"
    )
    assert res.status == "truncated"
    assert res.code == ""
    assert res.finish_reason == "length"
    assert "8192" in res.detail


@pytest.mark.parametrize(
    "content", [None, "", "   \n", "```rust\n```", "```", "```rust\n  \n```"]
)
def test_port_error_on_empty_content(content):
    res = port(runtime_with(client(content=content, finish_reason="stop")), "m", "x")
    assert res.status == "error"
    assert res.code == ""
    assert res.finish_reason == "stop"
    assert res.detail


def test_empty_reply_that_finished_normally_is_an_error_not_truncated():
    spec = ModelSpec(id="m", provider="p")
    res = _interpret_reply(spec, "", "stop")
    assert res.status == "error"


def test_port_truncated_when_reasoning_model_returns_none_content_at_length():
    res = port(runtime_with(client(content=None, finish_reason="length")), "m", "x")
    assert (res.status, res.finish_reason) == ("truncated", "length")


class APITimeoutError(Exception):  # stands in for openai.APITimeoutError
    pass


class ReadTimeout(OSError):
    pass


@pytest.mark.parametrize(
    "exc",
    [TimeoutError("slow"), APITimeoutError("Request timed out."), ReadTimeout("r")],
)
def test_port_timeout(exc):

    res = port(runtime_with(client(raises=exc)), "m", "x")
    assert res.status == "timeout"
    assert res.code == ""
    assert type(exc).__name__ in res.detail


def test_port_timeout_detected_through_subclass_mro():
    class Wrapped(APITimeoutError):
        pass

    assert port(runtime_with(client(raises=Wrapped("x"))), "m", "p").status == "timeout"


@pytest.mark.parametrize("exc", [RuntimeError("503"), ValueError("bad"), KeyError("k")])
def test_port_api_error(exc):
    res = port(runtime_with(client(raises=exc)), "m", "x")
    assert res.status == "error"
    assert res.code == ""
    assert type(exc).__name__ in res.detail


def test_port_unknown_model_is_error_and_makes_no_call():
    c = client()
    res = port(runtime_with(c), "nope", "x")
    assert res.status == "error"
    assert "nope" in res.detail
    assert c.calls == []


def test_port_malformed_response_is_error():
    c = client()
    c.chat.completions.create = lambda **kw: SimpleNamespace(choices=[])
    assert port(runtime_with(c), "m", "x").status == "error"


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


# --- prompts -----------------------------------------------------------------


@pytest.mark.parametrize("suffix", ["", ".exe"])
def test_user_prompt_uses_main_rs_and_formatted_compile_cmd(suffix):
    tc = Toolchain(rustc=Path("/x/rustc"), exe_suffix=suffix)
    prompt = user_prompt_for("print('hi')", {"os": "Linux"}, tc)
    expected = tc.compile_cmd(Path("main.rs"), Path(f"main{suffix}"))
    assert str(expected) in prompt
    assert "main.rs" in prompt
    assert "main.Rust" not in prompt
    assert "print('hi')" in prompt
    assert "Linux" in prompt


def test_messages_for_shape():
    tc = Toolchain(rustc=Path("/x/rustc"))
    msgs = messages_for("print(1)", "info", tc)
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert msgs[1]["content"] == user_prompt_for("print(1)", "info", tc)
    assert "main.Rust" not in msgs[0]["content"]
