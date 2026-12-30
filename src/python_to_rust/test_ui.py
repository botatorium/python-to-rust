"""Gradio hot-reload preview with stub callbacks: gradio src/python_to_rust/test_ui.py"""

import random

import gradio as gr

from python_to_rust.build_ui import build_ui
from python_to_rust.problems import load_problems
from python_to_rust.results import PortResult, RunResult
from python_to_rust.strings import LONG, MEDIUM_1, MEDIUM_2, SHORT
from python_to_rust.styles import CSS

models = ["model1", "model2", "model3", "model4"]

TEXTS = [SHORT, MEDIUM_1, MEDIUM_2, LONG]


def compile_and_run(code: str) -> RunResult:
    return random.choice(
        [
            RunResult(True, "run", random.choice(TEXTS), "", 0.012, 1.234),
            RunResult(False, "compile", "", "error[E0425]: cannot find value `x`", 0.9, 0.9),
            RunResult(False, "run", "", "thread 'main' panicked at src/main.rs:2", 0.01, 1.1),
            RunResult(
                False, "run", "", "Timed out after 30.0s while running.", 30.0, 1.1, timed_out=True
            ),
        ]
    )


def port(model_id: str, code: str) -> PortResult:
    return random.choice(
        [
            PortResult(status="ok", code=random.choice(TEXTS), finish_reason="stop"),
            PortResult(status="truncated", code="", detail=f"{model_id} hit the 8192-token limit.", finish_reason="length"),
            PortResult(status="timeout", code="", detail="APITimeoutError: Request timed out."),
            PortResult(status="error", code="", detail="RuntimeError: 503"),
        ]
    )


def run_python(code: str) -> RunResult:
    return RunResult(True, "run", random.choice(TEXTS), "", 0.5)


demo = build_ui(load_problems()["max_subarray_sum"], models, run_python, port, compile_and_run)

if __name__ == "__main__":
    demo.launch(css=CSS, theme=gr.themes.Monochrome(), inbrowser=True, show_error=True)
