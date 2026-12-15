# imports

import gradio as gr
from .core import models, run_python, port, compile_and_run
from .problems import max_subarray_sum
from .styles import CSS
from .build_ui import build_ui

def main() -> None:            
    ui = build_ui(max_subarray_sum, models, run_python, port, compile_and_run)

    ui.launch(css=CSS, theme=gr.themes.Monochrome(), inbrowser=True, show_error=True)

if __name__ == "__main__":
    main()