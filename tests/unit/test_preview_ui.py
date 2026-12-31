import random

import gradio as gr
from helpers import handlers

from python_to_rust.results import PortResult, RunResult


def test_preview_ui_module_imports_and_stubs_return_typed_results():
    import preview_ui

    assert isinstance(preview_ui.demo, gr.Blocks)

    random.seed(0)
    ports = [preview_ui.port("model1", "x") for _ in range(200)]
    assert all(isinstance(p, PortResult) for p in ports)
    assert {p.status for p in ports} >= {"ok", "truncated", "timeout", "error"}
    assert all(p.code for p in ports if p.status == "ok")
    assert all(p.detail for p in ports if p.status != "ok")

    runs = [preview_ui.compile_and_run("x") for _ in range(200)] + [
        preview_ui.run_python("x")
    ]
    assert all(isinstance(r, RunResult) for r in runs)
    assert {r.stage for r in runs} == {"run", "compile"}
    assert any(r.timed_out for r in runs)


def test_preview_ui_demo_runs_stub_handlers_through_adapters(monkeypatch):

    import preview_ui

    warnings = []

    monkeypatch.setattr(gr, "Warning", warnings.append)
    h = handlers(preview_ui.demo)

    random.seed(1)

    results = [h["port_adapter"]("model1", "x") for _ in range(40)]
    assert any(isinstance(r, str) for r in results)
    assert warnings

    out = h["compile_and_run_adapter"]("x")
    assert "run:" in out or "compile:" in out
