"""Gradio hot-reload preview with stub callbacks: uv run gradio dev/preview_ui.py"""

import random

import gradio as gr

from python_to_rust.build_ui import build_ui
from python_to_rust.problems import load_problems
from python_to_rust.results import PortResult, RunResult
from python_to_rust.styles import CSS

SHORT = """
Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua.

Lorem ipsum dolor sit amet, consectetur adipiscing elit. 
Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua.
"""

MEDIUM_1 = """
Lorem ipsum dolor sit amet, consectetur adipiscing elit. 

Sed do eiusmod tempor incididunt 
ut labore et dolore magna aliqua. 

Ut enim ad minim veniam, quis nostrud exercitation ullamco 
laboris nisi ut aliquip ex ea commodo consequat. 

Duis aute irure dolor in reprehenderit in 
voluptate velit esse cillum dolore eu fugiat nulla pariatur.

Lorem ipsum dolor sit amet, consectetur adipiscing elit. Integer nec odio. Praesent libero. Sed cursus ante dapibus diam. Sed nisi. Nulla quis sem at nibh elementum imperdiet. Duis sagittis ipsum. Praesent mauris. Fusce nec tellus sed augue semper porta. Mauris massa. Vestibulum lacinia arcu eget nulla. Class aptent taciti sociosqu ad litora torquent per conubia nostra, per inceptos himenaeos.

Lorem ipsum dolor sit amet, consectetur adipiscing elit. 

Sed do eiusmod tempor incididunt 
ut labore et dolore magna aliqua. 

Ut enim ad minim veniam, quis nostrud exercitation ullamco 
laboris nisi ut aliquip ex ea commodo consequat. 

Duis aute irure dolor in reprehenderit in 
voluptate velit esse cillum dolore eu fugiat nulla pariatur.
"""

MEDIUM_2 = """
Lorem ipsum dolor sit amet, consectetur adipiscing elit. 

Integer nec odio. 

Praesent libero. 

Sed cursus ante dapibus diam. 

Sed nisi. 

Nulla quis sem at nibh elementum imperdiet. 

Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat. Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur.

Duis sagittis ipsum. 

Praesent mauris. 

Fusce nec tellus sed augue semper porta. 

Mauris massa. 

Vestibulum lacinia arcu eget nulla. 

Class aptent taciti sociosqu ad litora torquent per conubia nostra, per inceptos himenaeos.
"""

LONG = """
Lorem ipsum dolor sit amet, consectetur adipiscing elit. 

Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. 

Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat. 

Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur. 

Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum.

Curabitur pretium tincidunt lacus. 

Nulla gravida orci a odio. 

Nullam varius, turpis et commodo pharetra, est eros bibendum elit, nec luctus magna felis sollicitudin mauris. 

Integer in mauris eu nibh euismod gravida. Duis ac tellus et risus vulputate vehicula. 

Donec lobortis risus a elit. Etiam tempor. Ut ullamcorper, ligula eu tempor congue, eros est euismod turpis, id tincidunt sapien risus a quam. 

Maecenas fermentum consequat mi. Donec fermentum. Pellentesque malesuada nulla a mi. 

Duis sapien sem, aliquet nec, commodo eget, consequat quis, neque. Aliquam faucibus, elit ut dictum aliquet, felis nisl adipiscing sapien, sed malesuada diam lacus eget erat. 

Cras mollis scelerisque nunc. Nullam arcu. Aliquam consequat. 

Curabitur augue lorem, dapibus quis, laoreet et, pretium ac, nisi. 

Aenean magna nisl, mollis quis, molestie eu, feugiat in, orci. In hac habitasse platea dictumst.
"""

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


demo = build_ui(load_problems(), models, run_python, port, compile_and_run)

if __name__ == "__main__":
    demo.launch(css=CSS, theme=gr.themes.Monochrome(), inbrowser=True, show_error=True)
