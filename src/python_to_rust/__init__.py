from functools import partial


def main() -> None:
    # Imports live here so `import python_to_rust` stays instant and side-effect-free.
    import gradio as gr

    from .build_ui import build_ui
    from .porter import port
    from .problems import load_problems
    from .runners import compile_and_run, run_python
    from .runtime import build_runtime
    from .styles import CSS

    runtime = build_runtime()
    ui = build_ui(
        load_problems()["max_subarray_sum"],
        runtime.model_ids,
        run_python,
        partial(port, runtime),
        partial(compile_and_run, toolchain=runtime.toolchain),
    )

    ui.launch(css=CSS, theme=gr.themes.Monochrome(), inbrowser=True, show_error=True)
