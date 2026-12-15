import gradio as gr

def build_ui(python, models, run_python, port, compile_and_run):
    # lying about cpp because Gradio doesn't support Rust
    with gr.Blocks(title=f"Port from Python to Rust") as ui:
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
                    label=f"Rust (generated)",
                    value="",
                    language="cpp",
                    lines=26,
                    max_lines=28,
                    interactive=False
                )

        with gr.Row(elem_classes=["controls"]):
            python_run = gr.Button("Run Python", elem_classes=["run-btn", "py"])
            model = gr.Dropdown(models, value=models[0], show_label=False)
            convert = gr.Button(f"Port to Rust", elem_classes=["convert-btn"])
            gen_run = gr.Button(f"Run Rust", elem_classes=["run-btn", "gen"])

        with gr.Row(equal_height=True):
            with gr.Column(scale=6):
                python_out = gr.TextArea(label="Python result", lines=8, elem_classes=["py-out"])
            with gr.Column(scale=6):
                gen_out = gr.TextArea(label=f"Rust result", lines=8, elem_classes=["gen-out"])

        convert.click(fn=port, inputs=[model, python], outputs=[gen])
        python_run.click(fn=run_python, inputs=[python], outputs=[python_out])
        gen_run.click(fn=compile_and_run, inputs=[gen], outputs=[gen_out])

    return ui