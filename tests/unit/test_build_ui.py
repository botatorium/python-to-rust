import gradio as gr
import pytest
from helpers import handlers

from python_to_rust.build_ui import build_ui, format_run_result
from python_to_rust.results import PortResult, RunResult


def make_ui(
    port=None,
    run_python=None,
    compile_and_run=None,
    models=("a", "b"),
    problems=None,
):
    return build_ui(
        problems or {"max_subarray_sum": "print(1)"},
        list(models),
        run_python or (lambda code: RunResult(True, "run", "py\n", "", 0.5)),
        port or (lambda model_id, code: PortResult("ok", "fn main() {}")),
        compile_and_run or (lambda code: RunResult(True, "run", "rs\n", "", 0.01, 2.0)),
    )


def test_build_ui_builds_blocks_with_read_only_code_boxes_and_first_model_default():

    ui = make_ui()
    assert isinstance(ui, gr.Blocks)

    codes = [b for b in ui.blocks.values() if isinstance(b, gr.Code)]
    assert [c.interactive for c in codes] == [False, False]
    assert codes[0].value == "print(1)"

    dropdowns = {d.label: d for d in ui.blocks.values() if isinstance(d, gr.Dropdown)}
    assert dropdowns[None].value == "a"
    assert dropdowns["Problem"].value == "max_subarray_sum"
    assert set(handlers(ui)) == {
        "port_adapter",
        "run_python_adapter",
        "compile_and_run_adapter",
        "select_problem",
    }


def test_build_ui_with_no_models_does_not_crash():
    ui = make_ui(models=())
    dropdowns = {d.label: d for d in ui.blocks.values() if isinstance(d, gr.Dropdown)}
    assert dropdowns[None].value is None


def problem_dropdown(ui: gr.Blocks) -> gr.Dropdown:
    (dropdown,) = [
        b
        for b in ui.blocks.values()
        if isinstance(b, gr.Dropdown) and b.label == "Problem"
    ]
    return dropdown


def test_problem_dropdown_defaults_to_first_problem():
    ui = make_ui(
        problems={
            "fibonacci": "print('fib')",
            "kth_smallest": "print('kth')",
            "max_subarray_sum": "print(1)",
        }
    )
    dropdown = problem_dropdown(ui)
    assert dropdown.value == "fibonacci"
    codes = [b for b in ui.blocks.values() if isinstance(b, gr.Code)]
    assert codes[0].value == "print('fib')"


def test_selecting_a_problem_fills_python_and_clears_rust_and_results():
    ui = make_ui(problems={"max_subarray_sum": "print(1)", "fibonacci": "print('fib')"})
    select = handlers(ui)["select_problem"]
    assert select("fibonacci") == ("print('fib')", "", "", "")
    assert select("max_subarray_sum") == ("print(1)", "", "", "")

    (change,) = [f for f in ui.fns.values() if f.fn is select]
    python_box, rust_box = [b for b in ui.blocks.values() if isinstance(b, gr.Code)]
    python_out, rust_out = [
        b
        for b in ui.blocks.values()
        if isinstance(b, gr.TextArea) and b.label in ("Python result", "Rust result")
    ]
    assert change.outputs == [python_box, rust_box, python_out, rust_out]


def test_selecting_a_problem_cancels_in_flight_port_and_runs():
    ui = make_ui()
    ids = {f.api_name: i for i, f in ui.fns.items()}
    in_flight = {
        ids["port_adapter"],
        ids["run_python_adapter"],
        ids["compile_and_run_adapter"],
    }
    on_change = [
        d
        for d in ui.get_config_file()["dependencies"]
        if (problem_dropdown(ui)._id, "change") in d["targets"]
    ]
    assert any(set(d["cancels"]) == in_flight for d in on_change)


def test_port_adapter_ok_returns_code_and_passes_arguments(monkeypatch):
    calls = []
    warnings = []
    monkeypatch.setattr(gr, "Warning", warnings.append)

    def port(model_id, code):
        calls.append((model_id, code))
        return PortResult("ok", "fn main() {}")

    out = handlers(make_ui(port=port))["port_adapter"]("b", "print(2)")
    assert out == "fn main() {}"
    assert calls == [("b", "print(2)")]
    assert warnings == []


@pytest.mark.parametrize(
    ("result", "message"),
    [
        (PortResult("truncated", "", "hit the limit", "length"), "hit the limit"),
        (PortResult("timeout", "", "APITimeoutError: slow"), "APITimeoutError: slow"),
        (PortResult("error", "", "RuntimeError: 503"), "RuntimeError: 503"),
        (PortResult("error", ""), "Port failed (error)"),
    ],
)
def test_port_adapter_non_ok_warns_and_keeps_editor(result, message, monkeypatch):
    warnings = []
    monkeypatch.setattr(gr, "Warning", warnings.append)
    out = handlers(make_ui(port=lambda m, c: result))["port_adapter"]("a", "x")
    assert warnings == [message]
    assert out == gr.update()


def test_run_adapters_format_results():
    h = handlers(make_ui())
    assert h["run_python_adapter"]("x") == "py\n\nrun: 0.500s"
    assert h["compile_and_run_adapter"]("x") == "rs\n\nrun: 0.010s | compile: 2.000s"


def test_format_run_result_ok_with_and_without_compile_time():
    assert (
        format_run_result(RunResult(True, "run", "hi\n", "", 0.25))
        == "hi\n\nrun: 0.250s"
    )
    assert (
        format_run_result(RunResult(True, "run", "hi", "", 0.25, 1.5))
        == "hi\n\nrun: 0.250s | compile: 1.500s"
    )


def test_format_run_result_compile_error():
    res = RunResult(False, "compile", "", "error[E0425]", 0.9, 0.9)
    text = format_run_result(res)
    assert text == "[compile] error[E0425]\n\ncompile: 0.900s"
    assert "run:" not in text


@pytest.mark.parametrize(
    "stderr",
    ["\nTimed out after 30.0s while compiling.", "reworded timeout message", ""],
)
def test_format_run_result_compile_timeout_shows_only_compile_time(stderr):
    res = RunResult(False, "compile", "", stderr, 30.0, 30.0, timed_out=True)
    text = format_run_result(res)
    assert text.startswith("[timeout]")
    assert text.endswith("\n\ncompile: 30.000s")
    assert "run:" not in text


def test_format_run_result_run_error_falls_back_to_stdout_when_stderr_empty():
    res = RunResult(False, "run", "partial", "", 0.1, 1.0)
    assert format_run_result(res).startswith("[run] partial")
    res = RunResult(False, "run", "partial", "panicked", 0.1, 1.0)
    assert format_run_result(res).startswith("[run] panicked")


@pytest.mark.parametrize(
    "stderr",
    [
        "Timed out after 30s while running.",
        "Timed out after 30s while compiling.",  # wording must not pick the label
        "",
    ],
)
def test_format_run_result_run_timeout_shows_run_and_compile_time(stderr):
    res = RunResult(False, "run", "", stderr, 30.0, 1.0, timed_out=True)
    text = format_run_result(res)
    assert text.startswith("[timeout]")
    assert text.endswith("run: 30.000s | compile: 1.000s")


def test_format_run_result_python_timeout_shows_only_run_time():
    res = RunResult(False, "run", "start\n", "", 1.0, None, timed_out=True)
    text = format_run_result(res)
    assert text.startswith("[timeout]")
    assert text.endswith("\n\nrun: 1.000s")
    assert "compile:" not in text
