# ============================================================================
# porter.py — port Python to Rust: build the prompt, ask the model, clean the reply
# Depends on: models, results, runtime, toolchain.
# ============================================================================

import re
from pathlib import Path
from typing import Any

from .models import ModelSpec, RegisteredModel
from .results import PortResult
from .runtime import Runtime
from .toolchain import SOURCE_EXTENSION, Toolchain

LANGUAGE = "Rust"

SYSTEM_PROMPT = (
    f"You are an assistant that reimplements Python code in {LANGUAGE}. "
    f"Respond only with {LANGUAGE} code for a single file, main.{SOURCE_EXTENSION}. "
    "No explanation, no markdown. Keep the output identical to the Python code's "
    "output and make it as fast as possible. Use only the standard library. "
    "Use wrapping or checked arithmetic wherever Python's unbounded ints would "
    "overflow."
)


def port(runtime: Runtime, model_id: str, python_code: str) -> PortResult:
    """Ask model_id to port python_code to Rust. Never raises; failures are a PortResult."""
    model = runtime.models.get(model_id)
    if model is None:
        return PortResult(
            status="error",
            code="",
            detail=f"Model {model_id!r} is not available. Available: {runtime.model_ids}",
        )
    try:
        reply, finish_reason = _ask_model(runtime, model, python_code)
    except Exception as exc:  # noqa: BLE001 - port() must never raise; any failure becomes a PortResult
        status = "timeout" if _is_timeout(exc) else "error"
        return PortResult(status=status, code="", detail=f"{type(exc).__name__}: {exc}")
    return _interpret_reply(model.spec, reply, finish_reason)


def messages_for(
    python_code: str, system_info: Any, toolchain: Toolchain
) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": user_prompt_for(python_code, system_info, toolchain),
        },
    ]


def user_prompt_for(python_code: str, system_info: Any, toolchain: Toolchain) -> str:
    compile_cmd = toolchain.compile_cmd(
        Path(f"main.{SOURCE_EXTENSION}"), Path(f"main{toolchain.exe_suffix}")
    )
    return (
        f"Port this Python code to {LANGUAGE}.\n"
        f"It will be saved as main.{SOURCE_EXTENSION} and compiled with:\n"
        f"{compile_cmd}\n"
        "Reply only with the code. Do not add explanations or markdown fences. "
        "Print exactly what the Python code prints.\n\n"
        f"System information:\n{system_info}\n\n"
        f"Python code:\n{python_code}\n"
    )


def _ask_model(
    runtime: Runtime, model: RegisteredModel, python_code: str
) -> tuple[str | None, str | None]:
    """Call the model once. Returns (reply text, finish_reason). May raise."""
    response = model.client.chat.completions.create(
        model=model.spec.id,
        messages=messages_for(python_code, runtime.system_info, runtime.toolchain),
        **model.spec.request_options(),
    )
    choice = response.choices[0]
    return choice.message.content, choice.finish_reason


def _interpret_reply(
    spec: ModelSpec, reply: str | None, finish_reason: str | None
) -> PortResult:
    """Turn a model reply into a PortResult: truncated, empty, or usable code."""
    if finish_reason == "length":
        return PortResult(
            status="truncated",
            code="",
            detail=f"{spec.id} hit the {spec.max_tokens}-token limit before finishing.",
            finish_reason=finish_reason,
        )
    code = _strip_fences(reply) if reply else ""
    if not code:
        return PortResult(
            status="error",
            code="",
            detail=f"{spec.id} returned no code.",
            finish_reason=finish_reason,
        )
    return PortResult(status="ok", code=code, finish_reason=finish_reason)


_FENCE = re.compile(r"```[^\n]*(?:\n|$)(.*?)(?:```|\Z)", re.DOTALL)


def _strip_fences(text: str) -> str:
    """Return the first markdown code block's contents, or the text if it has none."""
    match = _FENCE.search(text)
    return (match.group(1) if match else text).strip()


def _is_timeout(exc: BaseException) -> bool:
    """True for builtin and SDK timeout errors (any class with Timeout in its name)."""
    return isinstance(exc, TimeoutError) or any(
        "Timeout" in cls.__name__ for cls in type(exc).__mro__
    )
