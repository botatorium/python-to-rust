# Architecture Review: python-to-rust Module Layout

- **Reviewed repo:** `fordjm/python-to-rust`
- **Commit:** `88405a375619d347ae721a1021f46a2c53391efed45185effc7c4fbf62b45116` (2026-12-16)
- **Date:** 2026-12-17
- **Method:** Read the source at the commit above. The test suite was not re-run for this review. Every claim is labeled Measured, Inferred, or Guess.

## Verdict

The module split is sound.

- **Clean layering.** *Measured:* Gradio is imported only in `__init__.py` (lazily, inside `main()`), `build_ui.py`, and `test_ui.py`. `models.py`, `runtime.py`, `toolchain.py`, `porter.py`, `runners.py`, and `results.py` import no UI code. Following the imports in every module, there are zero import cycles. Each module's top level only defines names. *Inferred:* importing the package therefore has zero import-time side effects.
- **One owner of startup state.** *Measured:* `main()` calls `build_runtime()` once and binds the result with `functools.partial` (`partial(port, runtime)` and `partial(compile_and_run, toolchain=runtime.toolchain)`). `build_ui` receives plain model ids and callbacks, so it never sees `Runtime`. The same seam serves both `main()` and the hot-reload harness in `test_ui.py`.
- **Short reader hops.** *Inferred from the import graph:* startup takes 3–4 hops, each UI action (Port, Run Python, Run Rust) takes 4–5 hops, and hot reload through `test_ui.py` takes 2 hops.

### Dependency graph

Arrows point from importer to imported. *Measured from the import statements in `src/python_to_rust/`.*

```mermaid
flowchart TD
    init["__init__.py (main)"] -.->|lazy| gradio["gradio"]
    init -.->|lazy| build_ui
    init -.->|lazy| porter
    init -.->|lazy| problems
    init -.->|lazy| runners
    init -.->|lazy| runtime
    init -.->|lazy| styles
    test_ui --> gradio
    test_ui --> build_ui
    test_ui --> problems
    test_ui --> strings
    test_ui --> styles
    test_ui --> results
    build_ui --> gradio
    build_ui --> results
    runtime --> models
    runtime --> toolchain
    runtime -.->|lazy| system_info
    models -.->|lazy| clients["build_openai_api_client"]
    porter --> models
    porter --> results
    porter --> runtime
    porter --> toolchain
    runners --> models
    runners --> results
    runners --> toolchain
```

Leaves that depend on nothing in the package: `results`, `toolchain`, `build_openai_api_client`, `system_info`, `problems`, `strings`, `styles`. The one arrow that does not earn its place is `runners -> models` (Finding 2).

## Ranked Findings

### 1. Medium: `build_ui.py` parses a stage out of English error text (`results.py`, `runners.py`, `build_ui.py`)

- *Measured:* `runners._ProcessOutcome.to_run_result` emits `stage="timeout"` for both compile and run timeouts (`runners.py:131`). `RunResult.stage` is `Literal["run", "compile", "timeout"]` (`results.py:25`). `build_ui.format_run_result` checks `"while compiling" in res.stderr` (`build_ui.py:11–13`) to tell a compile timeout from a run timeout. Two modules share a contract through prose. A reworded timeout message would silently change the timing label.
- *Target shape:* Carry the distinction in `RunResult`: either `stage: Literal["compile", "run", "compile_timeout", "run_timeout"]`, or `stage: Literal["compile", "run"]` plus `timed_out: bool`.
- *Smallest step:* Update `RunResult` in `results.py`, update `_ProcessOutcome.to_run_result` and `format_run_result`, and update the test at `tests/test_app.py:259`. Other tests that assert `stage == "timeout"` (in `tests/test_runners.py` and `tests/test_app.py`) will need the same update.

### 2. Medium: API-key env var names have two owners, forcing `runners.py` to import `models.py`

- *Measured:* `API_KEY_ENV_VARS` lives in `models.py:10`. The same three names are repeated as string literals in `build_openai_api_client.py:18,22,26`. `runners.py:17` imports `models.py` only so `_child_env()` can strip those keys before running generated code. The subprocess runner has no reason to know about the LLM model registry.
- *Target shape:* One owner in `build_openai_api_client.py`, imported by both `models.py` and `runners.py`. That severs `runners -> models`.
- *Smallest step:* Move `API_KEY_ENV_VARS` to `build_openai_api_client.py`, build it from or alongside the three literals there, and update both imports.

### 3. Low–Medium: `system_info.py` (355 lines) carries about 150 lines of unused probes from the deleted LLM-flag step

- *Measured:* `system_info.py` is 355 lines. `resolve_toolchain` reads only `rust_info["rustc"]["path"]` (`toolchain.py:62–66`). `retrieve_system_info()` is used only as prompt text in `porter.py:64`. The package-manager, C/C++ compiler, cmake/ninja, and linker probes now exist only as prompt padding. The docstring at `system_info.py:224–231` still describes the old flag-picking job.
- *Guess:* Whether that extra dump improves the generated Rust is unmeasured.
- *Target shape:* Keep OS, CPU, and `rustc` path/version. Delete the unused probes if they do not improve the benchmark.
- *Smallest step:* Port `max_subarray_sum` once with full `system_info` and once with OS + CPU + `rustc` version. If the generated Rust is no slower, cut the dead probes.

### 4. Low: Minor ownership drift (`toolchain.py`, `models.py`, `test_ui.py`)

- *Measured:* `LANGUAGE = "Rust"` lives in `toolchain.py:13`, though only `porter.py` uses it (`porter.py:13,16,17,59`). `SOURCE_EXTENSION` is shared by `porter` and `runners`, so it stays in `toolchain.py`.
- *Measured:* The `ModelSpec.provider` strings in `DEFAULT_SPECS` (`models.py:35–43`) and the factory dict in `load_model_registry` (`models.py:93–97`) are two separate maps. A typo in either silently drops a model (`models.py:104–106`). That is tolerable at three models and worth merging into one map if the roster grows.
- *Measured:* `test_ui.py` and `strings.py` (whose only caller is `test_ui.py`) ship inside `src/python_to_rust/`. Since `tests/test_app.py:363–399` tests them, leaving them there is a packaging choice, not dead code.

## Closing

The block is cut cleanly along the grain. Only the first two joints still wobble, and each has a small, checkable fix.
