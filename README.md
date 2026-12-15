# python-to-rust

Local Gradio app that ports Python to Rust with an LLM, then compiles and runs both so you can compare output and timing.

## DEPENDENCY KNOWN ISSUES: 
orjson 3.13.0, through gradio ([OSV PYSEC-2026-4403](https://osv.dev/vulnerability/PYSEC-2026-4403) and 4404 to 4406). There's still no fixed release, so keep Gradio on localhost and don't use share=True.

## Prerequisites

- [uv](https://docs.astral.sh/uv/)
- `rustc` on your PATH (install from https://rustup.rs)
- At least one API key, set in the environment or in a `.env` file (the .env wins):
  - `OPENAI_API_KEY` for `gpt-6.1-sol`
  - `GROK_API_KEY` for `grok-4`
  - `GROQ_API_KEY` for `openai/gpt-oss-120b`

Only models whose key is set appear in the dropdown.

## Run

```
uv run python-to-rust
```

## Test

```
uv run pytest
```

The tests that compile Rust are skipped when `rustc` is missing.
