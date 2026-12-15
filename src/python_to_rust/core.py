import io
import sys
import subprocess
import json

from .build_openai_api_client import build_grok_api_client, build_groq_api_client, build_openai_api_client
from .system_info import retrieve_system_info, rust_toolchain_info

openai = build_openai_api_client()
grok = build_grok_api_client()
groq = build_groq_api_client()

models = ["gpt-6.1-sol", "grok-4", "openai/gpt-oss-120b",]
clients = {"gpt-6.1-sol": openai, "grok-4": grok, "openai/gpt-oss-120b": groq,}

language = "Rust"
extension = "rs"

system_info = retrieve_system_info()

def fetch_compile_and_run_commands():
    print("Gathering system info...")
    
    rust_info = rust_toolchain_info()
    
    message = f"""
    Here is a report of the system information for my computer.
    I want to run a Rust compiler to compile a single rust file called main.rs and then execute it in the simplest way possible.
    Please reply with whether I need to install a Rust toolchain to do this. If so, please provide the simplest step by step instructions to do so.

    If I'm already set up to compile Rust code, then I'd like to run something like this in Python to compile and execute the code:
    ```python
    compile_command = # something here - to achieve the fastest possible runtime performance
    compile_result = subprocess.run(compile_command, check=True, text=True, capture_output=True)
    run_command = # something here
    run_result = subprocess.run(run_command, check=True, text=True, capture_output=True)
    return run_result.stdout
    ```
    Please tell me exactly what I should use for the compile_command and run_command.
    Have the maximum possible runtime performance in mind; compile time can be slow. Fastest possible runtime performance for this platform is key.
    
    Return your answer as a JSON object with exactly these two keys:
    - "compile_command": a list of strings (the full rustc invocation)
    - "run_command": a list of strings (how to run the resulting binary)

    Example:
    {{
      "compile_command": ["rustc", "main.rs", "-C", "opt-level=3", ...],
      "run_command": ["./main"]
    }}

    System information:
    {system_info}

    Rust toolchain information:
    {rust_info}
    """

    print("Optimizing Rust compile command for your system, takes about 45 seconds...")

    response = openai.chat.completions.create(model=models[0], messages=[{"role": "user", "content": message}], response_format={"type": "json_object"})
    data = json.loads(response.choices[0].message.content)

    print(data)
    
    return data["compile_command"], data["run_command"]
        
compile_command, run_command = fetch_compile_and_run_commands()

def compile_and_run(code):
    write_output(code)
    try:
        subprocess.run(compile_command, check=True, text=True, capture_output=True)
        run_result = subprocess.run(run_command, check=True, text=True, capture_output=True)
        return run_result.stdout
    except subprocess.CalledProcessError as e:
        return f"An error occurred:\n{e.stderr}"

def port(model, python):
    client = clients[model]
    reasoning_effort = "high" if 'gpt' in model else None
    response = client.chat.completions.create(model=model, messages=messages_for(python), reasoning_effort=reasoning_effort)
    reply = response.choices[0].message.content
    reply = reply.replace('```rust','').replace('```','')
    return reply
    
def run_python(code):
    globals_dict = {"__builtins__": __builtins__}

    buffer = io.StringIO()
    old_stdout = sys.stdout
    sys.stdout = buffer

    try:
        exec(code, globals_dict)
        output = buffer.getvalue()
    except Exception as e:
        output = f"Error: {e}"
    finally:
        sys.stdout = old_stdout

    return output

system_prompt = f"""
Your task is to convert Python code into high performance Rust code.
Respond only with Rust code. Do not provide any explanation other than occasional comments.
The Rust response needs to produce an identical output in the fastest possible time.
"""

def user_prompt_for(python):
    return f"""
Port this Python code to Rust with the fastest possible implementation that produces identical output in the least time.
The system information is:
{system_info}
Your response will be written to a file called main.Rust and then compiled and executed; the compilation command is:
{compile_command}
Respond only with Rust code.
Python code to port:

```python
{python}
```
"""

def messages_for(python):
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt_for(python)}
    ]

def write_output(code):
    with open(f"main.{extension}", "w") as f:
        f.write(code)