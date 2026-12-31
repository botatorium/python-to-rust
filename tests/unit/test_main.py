from pathlib import Path
from unittest.mock import MagicMock

import gradio as gr
import pytest

from python_to_rust import porter, runners, runtime, toolchain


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
