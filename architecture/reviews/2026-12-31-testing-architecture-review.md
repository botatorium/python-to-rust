# Architecture Review: python-to-rust Testing Architecture

- **Author:** Archimedes the Architect
- **Reviewed repo:** `fordjm/python-to-rust`
- **Commit:** `2e46adb240931eb8ac2a7a452644dfa584494eb31c2ab196bf85ea970c64b4d1` (upstream `main`, 2026-12-31, merge of PR #17)
- **Date:** 2026-12-31
- **Method:** Read every file under `tests/` and `src/python_to_rust/`, plus `pyproject.toml`, `.github/workflows/ci.yaml`, and the PR template. Ran the suite, timed it per file, measured coverage, and ran every problem file through `run_python` twice. Every claim is labeled Measured, Inferred, or Guess.

## Verdict

The tests are thorough and mostly well aimed. They are not yet organized.

- **Behavior is covered well.** *Measured:* 171 tests pass. Excluding the problem files, coverage is about 94%; the remaining misses are mostly `system_info.py` branches for other operating systems (see Coverage). Failure paths for porting, compiling, running, and timeouts are each tested.
- **There is no unit/acceptance split.** *Measured:* one flat `tests/` folder, no registered markers, and CI runs `uv run pytest` with no selection. Five tests that call the real `rustc` take about 80% of the suite's time, and they sit in the same file as the fast tests.
- **The test files do not follow the modules.** *Measured:* `tests/test_app.py` tests five different subjects. `tests/test_import.py` repeats one of them. Model-spec tests are split across two files.
- **The problems are never run.** *Measured:* `tests/test_problems.py` checks that each problem compiles and imports only the standard library. No test executes a problem. A test that ran every problem existed and was removed in `3b7fc6b` (2026-12-30) in favor of the fast static check.

## Current Shape

*Measured* with `uv run pytest --collect-only -q` and one `uv run pytest -q` run per file, on Linux with `rustc` 1.85.1 installed. Counts include parametrized cases.

| Test file | Tests | Covers | Time |
| --- | ---: | --- | ---: |
| `tests/test_app.py` | 49 | Import side effects, `build_openai_api_client.py`, `build_ui.py` and `format_run_result`, `main()` wiring, `test_ui.py` | 3.41s |
| `tests/test_runners.py` | 36 | `runners.py`: `compile_and_run`, `run_python`, `_run_process`, timing fields, decoding | 37.23s |
| `tests/test_porter.py` | 32 | `porter.py`: replies, fences, timeouts, errors, prompts | 0.03s |
| `tests/test_resolve_toolchain.py` | 21 | `toolchain.py` | 0.03s |
| `tests/test_build_runtime_and_registry.py` | 19 | `runtime.py`, `models.load_model_registry`, `.env` loading, one `DEFAULT_SPECS` test | 0.48s |
| `tests/test_problems.py` | 6 | `problems.load_problems` and static checks on each problem file | 0.01s |
| `tests/test_models.py` | 4 | `models.DEFAULT_SPECS` token parameter, checked through `port` | 0.02s |
| `tests/test_system_info.py` | 3 | `system_info.py` | 0.01s |
| `tests/test_import.py` | 1 | Import side effects of `runtime`, `porter`, `runners` | 0.06s |
| **Total** | **171** | | **41.95s** (full suite, one run) |

Support files: `tests/helpers.py` (86 lines). There is no `conftest.py`. *Measured.*

### Where the time goes

*Measured* from `--durations`:

| Test | Time | Why |
| --- | ---: | --- |
| `test_real_rustc_runtime_panic_and_infinite_loop` | 13.21s | Two real `rustc` compiles, plus a 1s run timeout |
| `test_real_rustc_run_timeout_keeps_compile_time` | 7.27s | Real `rustc` compile, plus a 1s run timeout |
| `test_real_rustc_compiles_and_runs` | 6.78s | Real `rustc` compile |
| `test_real_rustc_elapsed_is_run_time_not_compile_time` | 6.44s | Real `rustc` compile of the same program as the test above |
| `test_run_process_timeout_does_not_wait_for_grandchildren` | 2.01s | Real subprocess, 2s timeout |
| `test_run_python_timeout_keeps_partial_output` | 1.00s | Real Python subprocess, 1s timeout |
| `test_run_python_has_no_compile_time` | 0.51s | Real Python subprocess, 0.5s timeout |
| `test_real_subprocess_with_fake_rustc_script` | 0.51s | Shell-script `rustc`, 0.5s timeout |

The five `@needs_rustc` tests total 33.75s, about 80% of 41.95s. `test_real_rustc_compile_error` is the fifth, at 0.05s, because a failed compile returns early. No test calls the network or starts Gradio's server. *Measured:* the Gradio tests build `gr.Blocks` in process, at about 0.1–0.2s each.

### Markers and CI

- *Measured:* the only markers are two `skipif` aliases in `tests/helpers.py`: `needs_rustc` (5 tests) and `posix_only` (2 tests). No marker is registered in `pyproject.toml`, and none selects unit or acceptance tests.
- *Measured:* `.github/workflows/ci.yaml` runs `uv sync --locked`, `uv run ruff check .`, and `uv run pytest`. CI runs everything, on every PR and push to `main`.

### Coverage

*Measured* with `uv run --with pytest-cov pytest --cov=python_to_rust`. `pyproject.toml` and `uv.lock` were unchanged afterwards.

- Total 68% (604 statements, 192 missed).
- 165 of the 192 misses are the five problem files, which are read as text and never imported. That is expected.
- Without the problem files, coverage is about 94% (Inferred from those counts). The remaining misses are `system_info.py` branches for other operating systems (25 statements), the Windows `taskkill` branch in `runners.py:34`, and the `demo.launch` line in `test_ui.py:49`.

## Ranked Findings

### 1. Medium: The problem files are never executed, so the benchmark inputs have no acceptance test

- *Measured:* `tests/test_problems.py` runs `compile()` on each problem, checks that the source text contains `"Execution Time:"`, and walks the AST for non-stdlib imports. It never calls `run_python`.
- *Measured:* commit `3b7fc6b` (2026-12-30) deleted `test_every_loaded_problem_runs_and_prints_a_result_before_timing`, which ran every problem through `run_python`, and replaced it with the static check, under the message "use a fast problem contract test".
- *Measured:* I ran each problem through `run_python` twice. All five exit ok. One pass over all five takes about 48s; `max_subarray_sum` alone takes about 34s. Full stdout differs between runs only in the `Execution Time:` line. With that line removed, the two runs are identical for every problem.
- *Inferred:* a problem that compiles but crashes at run time, or prints nothing before its timing line, passes today's suite. The static check also matches `"Execution Time:"` anywhere in the source, including a comment.
- *Target shape:* an acceptance test, parametrized over `load_problems()`, that runs each problem through `run_python`, asserts `ok`, asserts one result line before exactly one `Execution Time:` line, and asserts the result lines are the same on a second run. Keep the static checks as the fast unit test.
- *Cost of the target:* about 48s per run, and about 96s if determinism is checked with a second run. *Inferred:* that belongs in the acceptance folder, not in the fast loop.
- *Smallest step:* add `tests/acceptance/test_problems_run.py` with the single-run check. Record the expected result line of each problem as data, so a later change to a problem is a deliberate edit.

### 2. Medium: No split between unit and acceptance tests, and the slow real-`rustc` tests are mixed in with the fast ones

- *Measured:* all nine test files sit directly in `tests/`. `test_runners.py` holds both the fake-`_spawn` unit tests and the five real-`rustc` tests, and takes 37.23s of the 41.95s suite.
- *Measured:* `run_python` tests and several `compile_and_run` tests start real subprocesses (Python itself, or shell scripts standing in for `rustc`). They are slower than pure tests but each finishes in about 2s or less.
- *Inferred:* a developer changing `porter.py` waits about 42s for feedback that 8s would give.
- *Target shape:* two folders, `tests/unit/` and `tests/acceptance/`. The rule for placement is in Proposed Test Layout below. Real `rustc` compiles are acceptance tests. Real subprocesses that run Python or a shell script stay unit tests, because they test one module through its own boundary and are fast. CI keeps running both folders with plain `uv run pytest`, so nothing is lost. The fast local loop is `uv run pytest tests/unit`.
- *Why folders over markers:* *Inferred:* a folder is visible in the file tree and needs no registration. Markers would also work, but they add a second place to look.
- *Why not split CI into two jobs:* *Inferred:* at 42s total there is nothing to gain, and a separate acceptance job could be skipped by accident. Revisit if acceptance grows past a few minutes.
- *Smallest step:* `git mv` the five `@needs_rustc` tests into `tests/acceptance/test_rustc.py`. Confirm the collected count is still 171.

### 3. Medium: Test files overlap, and `test_app.py` has no single subject

- *Measured:* `tests/test_app.py` (49 tests) covers five subjects: import side effects, the client builders in `build_openai_api_client.py`, `build_ui.py`, `main()` wiring in `__init__.py`, and the `test_ui.py` preview module.
- *Measured:* the import contract has two owners. `tests/test_import.py::test_import_is_fast_offline_and_side_effect_free` imports `runtime`, `porter`, and `runners`. `tests/test_app.py::test_import_package_is_fast_offline_and_pulls_no_third_party_modules` imports the package. Both use the same socket-blocking prelude, the same 3.0s budget, and the same `probe_env()` helper. `test_app.py` also has `test_import_client_module_has_no_side_effects_and_does_not_load_dotenv` and `test_init_has_no_main_block`.
- *Measured:* model-spec tests are split. `test_default_specs_reasoning_effort` is in `test_build_runtime_and_registry.py`. `test_default_specs_max_tokens_param` is in `test_models.py`. `test_models.py` also holds `test_port_sends_each_models_token_limit_parameter`, which calls `port` and builds a runtime through `helpers.build`.
- *Measured:* real-`rustc` work repeats. `test_real_rustc_compiles_and_runs` and `test_real_rustc_elapsed_is_run_time_not_compile_time` both compile `fn main() { println!("ok"); }` and check success (6.78s and 6.44s). `test_real_rustc_runtime_panic_and_infinite_loop` and `test_real_rustc_run_timeout_keeps_compile_time` both compile and time out `fn main() { loop {} }` (part of 13.21s, and 7.27s).
- *Measured:* `test_run_python_timeout_keeps_partial_output` and `test_run_python_has_no_compile_time` both run a 30s sleep under a short timeout (1.00s and 0.51s).
- *Inferred:* the overlap is small in assertions but real in time. The repeated compiles cost about 13s per suite run.
- *Target shape and owner for each behavior:*

| Behavior | Today | Owner in the target |
| --- | --- | --- |
| Import is fast, offline, side-effect free | `test_import.py`, `test_app.py` (3 tests) | `tests/unit/test_import.py` |
| Client builders and key handling | `test_app.py` | `tests/unit/test_clients.py` |
| `build_ui`, adapters, `format_run_result` | `test_app.py` | `tests/unit/test_build_ui.py` |
| `main()` wiring | `test_app.py` | `tests/unit/test_main.py` |
| `test_ui.py` preview stubs | `test_app.py` | `tests/unit/test_preview_ui.py` |
| `DEFAULT_SPECS` contents | `test_models.py`, `test_build_runtime_and_registry.py` | `tests/unit/test_models.py` |
| Token-limit parameter sent by `port` | `test_models.py` | `tests/unit/test_porter.py` |
| Real `rustc` success and timing | two tests in `test_runners.py` | one test in `tests/acceptance/test_rustc.py` |
| Real `rustc` run timeout | two tests in `test_runners.py` | one test in `tests/acceptance/test_rustc.py` |

- *Smallest step:* move the three import tests from `test_app.py` into `test_import.py`, keeping one shared probe helper. Then split the rest of `test_app.py` by the table. Each move is checkable by the collected count and a green run.

### 4. Low–Medium: Some tests pin internals

- *Measured:* `test_runners.py` replaces the private `runners._spawn` with `FakeRun` in 15 places, and replaces `runners.time.perf_counter` in 3. `FakeRun`'s docstring says "Replaces subprocess.run", which is no longer what it does.
- *Measured:* `test_all_subprocess_calls_decode_as_utf8_with_replace` asserts the `encoding` and `errors` keyword arguments passed to `_spawn`. `test_run_python_survives_non_utf8_and_non_ascii_output` and `test_compile_diagnostics_and_program_output_with_odd_bytes` check the same behavior by observing output.
- *Measured:* `test_run_python_default_timeout_is_300_seconds` asserts both the timeout passed to `_spawn` and the value of the constant `PYTHON_RUN_TIMEOUT_S`.
- *Measured:* `test_app.py` reaches into Gradio internals: `handlers()` reads `ui.fns`, one test reads `change.outputs`, and `test_selecting_a_problem_cancels_in_flight_port_and_runs` reads `ui.get_config_file()["dependencies"]` and `cancels`.
- *Measured:* `test_build_runtime_uses_default_clients_and_lazy_system_info` swaps `sys.modules["python_to_rust.system_info"]` and patches the three client builders on `models`. Three `.env` tests patch `dotenv.load_dotenv`.
- *Inferred:* the `_spawn` patches are a reasonable unit seam today, because the real subprocess path is covered by other tests in the same file. The Gradio checks are the most brittle: a Gradio upgrade can rename those attributes without changing what the user sees.
- *Target shape:* keep the `_spawn` seam. Delete `test_all_subprocess_calls_decode_as_utf8_with_replace`, since the output tests already prove decoding. Fix the `FakeRun` docstring. Leave the Gradio checks until a Gradio upgrade breaks them, then replace them with a check through Gradio's public API if one exists.
- *Smallest step:* delete the decoding kwargs test and correct the docstring.

### 5. Low: Shared helpers are imported by module name, and there is no `conftest.py`

- *Measured:* eight test files use `from helpers import ...`. This works because pytest puts `tests/` on `sys.path`. `helpers.py` mixes skip markers, the fake `rustc` file, fake clients, runtime builders, and `probe_env`.
- *Measured:* `build()` in `helpers.py` takes `monkeypatch` as an argument and changes `PATH`. `runtime_with()` builds a `Runtime` directly. Two ways to get a runtime for a test.
- *Inferred:* moving files into subfolders keeps this working under pytest's default import mode, but the helper import is implicit. Fixtures in `conftest.py` are found without imports.
- *Target shape:* `tests/conftest.py` holding the shared fixtures and markers. Keep plain builder functions importable from one module if fixtures would hide too much.
- *Smallest step:* move `needs_rustc`, `posix_only`, and `probe_env` into `tests/conftest.py` when the folders are created.

## Proposed Test Layout

```
tests/
  conftest.py                  # shared fixtures, needs_rustc, posix_only, probe_env
  helpers.py                   # fake clients and runtime builders (or folded into conftest.py)
  unit/
    test_import.py             # import side effects, package and modules
    test_clients.py            # build_openai_api_client.py
    test_models.py             # DEFAULT_SPECS, ModelRegistry
    test_runtime.py            # build_runtime, .env loading
    test_toolchain.py          # resolve_toolchain, Toolchain
    test_system_info.py
    test_porter.py
    test_runners.py            # fakes, plus real Python and shell-script subprocesses
    test_build_ui.py           # build_ui, adapters, format_run_result
    test_main.py               # __init__.main wiring
    test_preview_ui.py         # test_ui.py stubs
    test_problems.py           # load_problems and static problem checks
  acceptance/
    test_rustc.py              # the five @needs_rustc tests, merged to three
    test_problems_run.py       # every problem runs through run_python
```

**Where a new test goes.** Put it in `tests/acceptance/` if it compiles with the real `rustc`, runs a file from `problems/`, or crosses from the UI callbacks through to a real runner. Put everything else in `tests/unit/`, in the file named for the module that owns the behavior. A test that needs a fake model, a fake `rustc`, or a fake clock is a unit test.

**Running.** CI: `uv run pytest` (both folders). Fast local loop: `uv run pytest tests/unit`. Acceptance only: `uv run pytest tests/acceptance`.

## Implementation Design Improvements Inspired by the Tests

These are implementation recommendations, not test changes. None is required for the test plan.

### I1. `test_ui.py` and `strings.py` ship inside the installed package

- *Measured:* `src/python_to_rust/test_ui.py` is a Gradio hot-reload preview with stub callbacks. `strings.py` has one caller, `test_ui.py`. `tests/test_app.py` imports `test_ui` and builds its `demo` at import time. The 2026-12-17 review noted the same placement.
- *Inferred:* a preview harness named `test_ui` inside the package invites confusion with the test suite, and pytest would collect it if `testpaths` ever included `src`.
- *Target shape:* move the preview to a top-level `dev/preview_ui.py`, with the lorem strings beside it or inline. The package then holds only runtime code.
- *Smallest step:* move both files and update the two imports in the preview test.

### I2. `main()` wiring can only be tested by patching module attributes

- *Measured:* `test_main_binds_runtime_and_launches` patches `runtime.build_runtime`, `porter.port`, `runners.compile_and_run`, and `build_ui.build_ui` on their modules, because `main()` imports them lazily inside the function body.
- *Inferred:* the lazy imports exist to keep `import python_to_rust` free of side effects, which `test_import` protects. So the patching is the price of that property, and it works.
- *Target shape:* leave `main()` as it is. An injected composition function would add a layer with one caller. *Judgment:* the seam does not earn its place while the wiring test passes and stays short.

### I3. `runners._spawn` is the process seam, but it is private

- *Measured:* 15 monkeypatches target `runners._spawn`. `compile_and_run` and `run_python` take no runner argument.
- *Inferred:* injecting a spawn callable would make the seam explicit, but it would add a parameter that only tests pass.
- *Target shape:* keep `_spawn` as the seam and treat it as part of the module's test contract. Do not inject.

### I4. Problem output mixes the result with a timing line

- *Measured:* every problem prints its result and then `Execution Time: ...`. The result lines are stable across runs; the timing line is not.
- *Inferred:* any future Python-vs-Rust output comparison, in tests or in the UI, must ignore the timing line. Today the user compares the two result boxes by eye.
- *Target shape:* if a comparison is added, put one function in the package that splits a run's stdout into result lines and timing, and use it in both the UI and the acceptance test. Until then, the acceptance test can strip the timing line itself.
- *Smallest step:* none now. Record the rule in the acceptance test.

## Sequenced Plan

Each step is independently verifiable: the collected count stays 171 unless the step says otherwise, and `uv run pytest -q` passes.

1. **First step:** create `tests/acceptance/` and move the five `@needs_rustc` tests from `tests/test_runners.py` into `tests/acceptance/test_rustc.py`. Move the rest of `tests/` under `tests/unit/`. No assertion changes. Verify: 171 collected, and `uv run pytest tests/unit -q` finishes in well under 10s.
2. Move the three import tests out of `test_app.py` into `test_import.py`, with one probe helper.
3. Split the rest of `test_app.py` into `test_clients.py`, `test_build_ui.py`, `test_main.py`, and `test_preview_ui.py`.
4. Move `test_default_specs_reasoning_effort` into `test_models.py`, and `test_port_sends_each_models_token_limit_parameter` into `test_porter.py`. Delete `test_models.py` if it is then empty, or keep it for the spec tests.
5. Merge the repeated real-`rustc` tests: one success-and-timing test, one run-timeout test, keep the compile-error and panic checks. Verify the acceptance folder's time drops by about 13s.
6. Delete `test_all_subprocess_calls_decode_as_utf8_with_replace` and fix the `FakeRun` docstring.
7. Add `tests/acceptance/test_problems_run.py`: every problem runs through `run_python`, exits ok, and prints a result line before its timing line.
8. Move shared fixtures and markers into `tests/conftest.py`.
9. Optional, implementation: move `test_ui.py` and `strings.py` out of the package (I1).

Steps 1 through 8 touch only `tests/`. They are for PyWrighter, not for this review.

## Verification

*Measured* on upstream `main` at `2e46adb`, Linux, Python 3.12.16, `rustc` 1.85.1:

| Command | Result |
| --- | --- |
| `uv sync --locked` | Succeeded |
| `uv run pytest -q --durations=30` | 171 passed in 41.95s |
| `uv run pytest --collect-only -q` | 171 collected |
| `uv run pytest -q <file>` per file | See Current Shape; `test_runners.py` 37.23s, `test_app.py` 3.41s, all others under 0.5s |
| `uv run --with pytest-cov pytest --cov=python_to_rust -q` | 171 passed; total coverage 68%, about 94% excluding problem files; `pyproject.toml` and `uv.lock` unchanged |
| Each problem through `run_python`, twice | 5 of 5 ok; result lines identical across runs; timing lines differ; about 48s for one pass over all five |

## Closing

The tests measure the right things. They are stored by the order they were written, not by what they test, and the slowest ones share a drawer with the fastest. Two folders and one owner per behavior put each test where a reader looks for it.
