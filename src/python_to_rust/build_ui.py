from collections.abc import Callable, Sequence

import gradio as gr

from .results import PortResult, RunResult


def format_run_result(res: RunResult) -> str:
    """Render a RunResult for a result box: output or error, then timing."""
    if res.ok:
        body = res.stdout
    else:
        body = f"[{res.stage}] {res.stderr or res.stdout}"
    never_ran = res.stage == "compile" or (
        res.stage == "timeout" and "while compiling" in res.stderr
    )
    if never_ran:
        timing = f"compile: {res.elapsed_s:.3f}s"
    else:
        timing = f"run: {res.elapsed_s:.3f}s"
        if res.compile_elapsed_s is not None:
            timing += f" | compile: {res.compile_elapsed_s:.3f}s"
    return f"{body.rstrip()}\n\n{timing}"


def build_ui(
    python: str,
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

    # lying about cpp because Gradio doesn't support Rust
    with gr.Blocks(title="Port from Python to Rust") as ui:
        with gr.Row(equal_height=True):
            with gr.Column(scale=6):
                python = gr.Code(
                    label="Python (original)",
                    value=python,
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

        convert.click(fn=port_adapter, inputs=[model, python], outputs=[gen])
        python_run.click(fn=run_python_adapter, inputs=[python], outputs=[python_out])
        gen_run.click(fn=compile_and_run_adapter, inputs=[gen], outputs=[gen_out])

    return ui
