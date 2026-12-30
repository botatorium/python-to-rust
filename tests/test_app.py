import random
import subprocess
import sys
import textwrap
from pathlib import Path
from unittest.mock import MagicMock

import gradio as gr
import pytest
from helpers import probe_env

from python_to_rust import build_openai_api_client as clients
from python_to_rust import porter, runners, runtime, toolchain
from python_to_rust.build_ui import build_ui, format_run_result
from python_to_rust.results import PortResult, RunResult

ROOT = Path(__file__).resolve().parent.parent

# --- import side effects ------------------------------------------------------


def _probe(code: str) -> subprocess.CompletedProcess:
    prelude = textwrap.dedent(
        """
        import socket, sys, time
        def no_net(*a, **k): raise AssertionError("network call at import")
        socket.socket.connect = no_net
        socket.create_connection = no_net
        socket.getaddrinfo = no_net
        """
    )

    return subprocess.run(
        [sys.executable, "-c", prelude + textwrap.dedent(code)],
        check=False,
        env=probe_env(),
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_import_package_is_fast_offline_and_pulls_no_third_party_modules():
    r = _probe(
        """
        t = time.perf_counter()
        import python_to_rust
        dt = time.perf_counter() - t
        heavy = [m for m in ("openai", "gradio", "dotenv", "httpx") if m in sys.modules]
        print(dt, heavy)
        """
    )
    assert r.returncode == 0, r.stderr
    seconds, heavy = r.stdout.split(" ", 1)
    assert float(seconds) < 3.0
    assert heavy.strip() == "[]"
    assert r.stderr == ""
    assert callable(__import__("python_to_rust").main)


def test_import_client_module_has_no_side_effects_and_does_not_load_dotenv():
    r = _probe(
        """
        import python_to_rust.build_openai_api_client
        print("dotenv" in sys.modules)
        """
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "False"
    assert r.stderr == ""


# --- build_openai_api_client --------------------------------------------------


@pytest.fixture
def no_keys(monkeypatch):
    for var in clients.API_KEY_ENV_VARS:
        monkeypatch.setenv(var, "x")
        monkeypatch.delenv(var)


@pytest.mark.parametrize(
    ("builder", "var", "base_url"),
    [
        (
            clients.build_openai_api_client,
            "OPENAI_API_KEY",
            "https://api.openai.com/v1/",
        ),
        (clients.build_grok_api_client, "GROK_API_KEY", "https://api.x.ai/v1/"),
        (
            clients.build_groq_api_client,
            "GROQ_API_KEY",
            "https://api.groq.com/openai/v1/",
        ),
    ],
)
def test_client_builders_read_their_key_and_never_print_it(
    builder, var, base_url, no_keys, monkeypatch, capsys
):
    monkeypatch.setenv(var, "sk-secret-abcdef")
    client = builder()
    assert client.api_key == "sk-secret-abcdef"
    assert str(client.base_url) == base_url
    out = capsys.readouterr()
    assert out.out == "" and out.err == ""


@pytest.mark.parametrize(
    ("builder", "var"),
    [
        (clients.build_openai_api_client, "OPENAI_API_KEY"),
        (clients.build_grok_api_client, "GROK_API_KEY"),
        (clients.build_groq_api_client, "GROQ_API_KEY"),
    ],
)
def test_client_builders_raise_naming_the_missing_key(builder, var, no_keys):

    with pytest.raises(clients.MissingAPIKeyError, match=var):
        builder()


@pytest.mark.parametrize("blank", ["", " ", "   ", "\t\n"])
@pytest.mark.parametrize(
    "builder",
    [
        clients.build_openai_api_client,
        clients.build_grok_api_client,
        clients.build_groq_api_client,
    ],
)
def test_client_builders_treat_blank_keys_as_missing(
    builder, blank, no_keys, monkeypatch
):
    for var in clients.API_KEY_ENV_VARS:
        monkeypatch.setenv(var, blank)
    with pytest.raises(clients.MissingAPIKeyError):
        builder()


def test_client_builders_strip_whitespace_around_keys(no_keys, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "  sk-padded \n")
    assert clients.build_groq_api_client().api_key == "sk-padded"


def test_missing_api_key_error_is_a_runtime_error():
    assert issubclass(clients.MissingAPIKeyError, RuntimeError)


def test_grok_and_groq_never_borrow_the_openai_key(no_keys, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "openai-only")

    with pytest.raises(clients.MissingAPIKeyError):
        clients.build_grok_api_client()
    with pytest.raises(clients.MissingAPIKeyError):
        clients.build_groq_api_client()


# --- build_ui -----------------------------------------------------------------


def handlers(ui: gr.Blocks) -> dict:
    # Skip Gradio's own cancel step, which has no handler function.
    return {f.api_name: f.fn for f in ui.fns.values() if f.fn is not None}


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


# --- __init__.main wiring -----------------------------------------------------


def test_main_binds_runtime_and_launches(monkeypatch):

    import python_to_rust
    from python_to_rust import build_ui as build_ui_module
    from python_to_rust import models as models_module
    from python_to_rust import runtime as runtime_module
    from python_to_rust import toolchain as toolchain_module
    from python_to_rust.problems import load_problems
    from python_to_rust.styles import CSS

    toolchain = toolchain_module.Toolchain(rustc=Path("/x/rustc"))

    runtime = runtime_module.Runtime(
        toolchain=toolchain,
        system_info="info",
        models=models_module.ModelRegistry(
            {
                m: models_module.RegisteredModel(models_module.ModelSpec(m, "p"), None)
                for m in ("m1", "m2")
            }
        ),
    )

    ui = MagicMock()
    fake_build_ui = MagicMock(return_value=ui)
    fake_port = MagicMock(return_value="ported")
    fake_compile = MagicMock(return_value="compiled")
    fake_build_runtime = MagicMock(return_value=runtime)

    monkeypatch.setattr(runtime_module, "build_runtime", fake_build_runtime)
    monkeypatch.setattr(porter, "port", fake_port)
    monkeypatch.setattr(runners, "compile_and_run", fake_compile)
    monkeypatch.setattr(build_ui_module, "build_ui", fake_build_ui)

    python_to_rust.main()
    fake_build_runtime.assert_called_once_with()

    (problem, model_ids, run_python, bound_port, bound_compile), kwargs = (
        fake_build_ui.call_args
    )

    assert kwargs == {}
    assert problem == load_problems()
    assert model_ids == ["m1", "m2"]
    assert run_python is runners.run_python
    assert bound_port("m2", "code") == "ported"

    fake_port.assert_called_once_with(runtime, "m2", "code")
    assert bound_compile("code") == "compiled"

    fake_compile.assert_called_once_with("code", toolchain=toolchain)
    (launch_args, launch_kwargs) = ui.launch.call_args
    assert launch_args == ()
    assert launch_kwargs["css"] == CSS
    assert launch_kwargs["inbrowser"] is True
    assert launch_kwargs["show_error"] is True
    assert isinstance(launch_kwargs["theme"], gr.themes.Monochrome)


def test_main_does_not_launch_when_runtime_fails(monkeypatch):

    import python_to_rust

    def boom():
        raise toolchain.ToolchainError("rustc not found")

    monkeypatch.setattr(runtime, "build_runtime", boom)

    with pytest.raises(toolchain.ToolchainError):
        python_to_rust.main()


# --- test_ui hot-reload module ----------------------------------------------


def test_test_ui_module_imports_and_stubs_return_typed_results():
    from python_to_rust import test_ui

    assert isinstance(test_ui.demo, gr.Blocks)

    random.seed(0)
    ports = [test_ui.port("model1", "x") for _ in range(200)]
    assert all(isinstance(p, PortResult) for p in ports)
    assert {p.status for p in ports} >= {"ok", "truncated", "timeout", "error"}
    assert all(p.code for p in ports if p.status == "ok")
    assert all(p.detail for p in ports if p.status != "ok")

    runs = [test_ui.compile_and_run("x") for _ in range(200)] + [
        test_ui.run_python("x")
    ]
    assert all(isinstance(r, RunResult) for r in runs)
    assert {r.stage for r in runs} == {"run", "compile"}
    assert any(r.timed_out for r in runs)


def test_test_ui_demo_runs_stub_handlers_through_adapters(monkeypatch):

    from python_to_rust import test_ui

    warnings = []

    monkeypatch.setattr(gr, "Warning", warnings.append)
    h = handlers(test_ui.demo)

    random.seed(1)

    results = [h["port_adapter"]("model1", "x") for _ in range(40)]
    assert any(isinstance(r, str) for r in results)
    assert warnings

    out = h["compile_and_run_adapter"]("x")
    assert "run:" in out or "compile:" in out


def test_init_has_no_main_block():

    import runpy

    import python_to_rust

    # A leftover `if __name__ == "__main__": main()` would run main() and fail on its relative imports.

    namespace = runpy.run_path(python_to_rust.__file__, run_name="__main__")

    assert callable(namespace["main"])
