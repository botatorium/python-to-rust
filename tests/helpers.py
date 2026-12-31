import os
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import gradio as gr
import pytest

from python_to_rust.models import ModelRegistry, ModelSpec, RegisteredModel
from python_to_rust.runtime import Runtime, build_runtime
from python_to_rust.toolchain import Toolchain

HAS_RUSTC = shutil.which("rustc") is not None
needs_rustc = pytest.mark.skipif(not HAS_RUSTC, reason="rustc not installed")
RUSTC_NAME = "rustc.exe" if sys.platform == "win32" else "rustc"


posix_only = pytest.mark.skipif(sys.platform == "win32", reason="uses sh scripts")


def factories(**clients):
    def make(v):
        def f():
            if isinstance(v, Exception):
                raise v
            return v

        return f

    return {k: make(v) for k, v in clients.items()}


def build(tmp_path, monkeypatch, **clients):
    fake_rustc(tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path))
    return build_runtime(
        client_factories=factories(**clients),
        system_info_fn=lambda: {"os": "test"},
        rust_info_fn=dict,
    )


def probe_env() -> dict[str, str]:
    """Minimal env for import probes; Windows needs these for socket/RNG init."""
    keep = ("SYSTEMROOT", "WINDIR", "SYSTEMDRIVE")
    return {k: v for k, v in os.environ.items() if k.upper() in keep}


def fake_rustc(tmp_path: Path) -> Path:
    p = tmp_path / RUSTC_NAME
    p.write_text("#!/bin/sh\n")
    p.chmod(0o755)
    return p


def client(api_key: object = "k", **create_kwargs: object) -> SimpleNamespace:
    """A fake OpenAI-style client; chat.completions.create records its calls."""
    calls: list[dict] = []

    def create(**kw):
        calls.append(kw)
        if "raises" in create_kwargs:
            raise create_kwargs["raises"]  # type: ignore[misc]
        choice = SimpleNamespace(
            message=SimpleNamespace(
                content=create_kwargs.get("content", "fn main() {}")
            ),
            finish_reason=create_kwargs.get("finish_reason", "stop"),
        )
        return SimpleNamespace(choices=[choice])

    c = SimpleNamespace(
        api_key=api_key,
        chat=SimpleNamespace(completions=SimpleNamespace(create=create)),
    )
    c.calls = calls  # type: ignore[attr-defined]
    return c


def runtime_with(c: SimpleNamespace, spec: ModelSpec | None = None) -> Runtime:
    spec = spec or ModelSpec(id="m", provider="p")
    return Runtime(
        toolchain=Toolchain(rustc=Path("/usr/bin/rustc")),
        system_info={"os": "test"},
        models=ModelRegistry({spec.id: RegisteredModel(spec, c)}),
    )


def handlers(ui: gr.Blocks) -> dict:
    # Skip Gradio's own cancel step, which has no handler function.
    return {f.api_name: f.fn for f in ui.fns.values() if f.fn is not None}
