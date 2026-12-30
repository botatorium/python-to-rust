from collections.abc import Callable, Mapping, Sequence

import gradio as gr

from .results import PortResult, RunResult


def format_run_result(res: RunResult) -> str:
    """Render a RunResult for a result box: output or error, then timing."""
    label = "timeout" if res.timed_out else res.stage
    body = res.stdout if res.ok else f"[{label}] {res.stderr or res.stdout}"
    if res.stage == "compile":
        timing = f"compile: {res.elapsed_s:.3f}s"
    else:
        timing = f"run: {res.elapsed_s:.3f}s"
        if res.compile_elapsed_s is not None:
            timing += f" | compile: {res.compile_elapsed_s:.3f}s"
    return f"{body.rstrip()}\n\n{timing}"


def build_ui(
    problems: Mapping[str, str],
    models: Sequence[str],
    run_python: Callable[[str], RunResult],
    port: Callable[[str, str], PortResult],
    compile_and_run: Callable[[str], RunResult],
) -> gr.Blocks:
    def port_adapter(model_id: str, code: str):
        res = port(model_id, code)
        if res.status == "ok":
            return res.code
        gr.Warning(res.detail or f"Port failed ({res.status})")
        return gr.update()

    def run_python_adapter(code: str) -> str:
        return format_run_result(run_python(code))

    def compile_and_run_adapter(code: str) -> str:
        return format_run_result(compile_and_run(code))

    def select_problem(name: str) -> tuple[str, str, str, str]:
        """Fill the Python box with the chosen problem and clear stale Rust and results."""
        return problems[name], "", "", ""

    # Keep the original problem selected when it is present; otherwise the first by name.
    if "max_subarray_sum" in problems:
        default_problem = "max_subarray_sum"
    else:
        default_problem = next(iter(problems), None)

    # lying about cpp because Gradio doesn't support Rust
    with gr.Blocks(title="Port from Python to Rust") as ui:
        problem = gr.Dropdown(
            list(problems),
            value=default_problem,
            label="Problem",
        )
        with gr.Row(equal_height=True):
            with gr.Column(scale=6):
                python = gr.Code(
                    label="Python (original)",
                    value=problems.get(default_problem, ""),
                    language="python",
                    lines=26,
                    max_lines=28,
                    interactive=False
                )
            with gr.Column(scale=6):
                gen = gr.Code(
                    label="Rust (generated)",
                    value="",
                    language="cpp",
                    lines=26,
                    max_lines=28,
                    interactive=False
                )

        with gr.Row(elem_classes=["controls"]):
            python_run = gr.Button("Run Python", elem_classes=["run-btn", "py"])
            model = gr.Dropdown(models, value=models[0] if models else None, show_label=False)
            convert = gr.Button("Port to Rust", elem_classes=["convert-btn"])
            gen_run = gr.Button("Run Rust", elem_classes=["run-btn", "gen"])

        with gr.Row(equal_height=True):
            with gr.Column(scale=6):
                python_out = gr.TextArea(label="Python result", lines=8, elem_classes=["py-out"])
            with gr.Column(scale=6):
                gen_out = gr.TextArea(label="Rust result", lines=8, elem_classes=["gen-out"])

        port_evt = convert.click(fn=port_adapter, inputs=[model, python], outputs=[gen])
        py_evt = python_run.click(
            fn=run_python_adapter, inputs=[python], outputs=[python_out]
        )
        rs_evt = gen_run.click(
            fn=compile_and_run_adapter, inputs=[gen], outputs=[gen_out]
        )
        # Cancel in-flight work so a late result can't land on the new problem.
        problem.change(
            fn=select_problem,
            inputs=[problem],
            outputs=[python, gen, python_out, gen_out],
            cancels=[port_evt, py_evt, rs_evt],
        )

    return ui
