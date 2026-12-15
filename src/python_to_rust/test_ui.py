import gradio as gr
import random
from strings import SHORT, MEDIUM_1, MEDIUM_2, LONG
from styles import CSS
from build_ui import build_ui

client1 = lambda: ""
client2 = lambda: ""
client3 = lambda: ""
client4 = lambda: ""

models = ["model1", "model2", "model3", "model4"]
clients = {"model1": client1, "model2": client2, "model3": client3, "model4": client4}

language = "Language"
max_subarray_sum = MEDIUM_1

def compile_and_run(code):
    return random.choice([SHORT, MEDIUM_1, MEDIUM_2, LONG])

def port(model, python):
    return random.choice([SHORT, MEDIUM_1, MEDIUM_2, LONG])

def run_python(code):
    return random.choice([SHORT, MEDIUM_1, MEDIUM_2, LONG])

demo = build_ui(max_subarray_sum, models, run_python, port, compile_and_run)

if __name__ == "__main__":
    demo.launch(css=CSS, theme=gr.themes.Monochrome(), inbrowser=True, show_error=True)