# ============================================================================
# runners.py — compile and run Rust, or run Python, each in its own subprocess
# Depends on: results, toolchain.
# ============================================================================

import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from .results import RunResult
from .toolchain import SOURCE_EXTENSION, Toolchain

PYTHON_RUN_TIMEOUT_S = 300.0  # slow laptops: the Python baseline can take minutes


def compile_and_run(
    code: str,
    toolchain: Toolchain,
    timeout_s: float = 30.0,
    *,
    compile_timeout_s: float | None = None,
) -> RunResult:
    """Compile then run Rust code. elapsed_s is run time; compile time is separate."""
    if compile_timeout_s is None:
        compile_timeout_s = timeout_s
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        workdir = Path(tmp)
        source = workdir / f"main.{SOURCE_EXTENSION}"
        binary = workdir / f"main{toolchain.exe_suffix}"
        source.write_text(code, encoding="utf-8")

        compiled = _run_process(
            toolchain.compile_cmd(source, binary),
            timeout_s=compile_timeout_s,
            cwd=workdir,
            doing="compiling",
        )
        if not compiled.succeeded:
            return compiled.to_run_result("compile", compile_elapsed_s=compiled.elapsed_s)

        ran = _run_process(
            toolchain.run_cmd(binary), timeout_s=timeout_s, cwd=workdir, doing="running"
        )
        return ran.to_run_result("run", compile_elapsed_s=compiled.elapsed_s)


def run_python(code: str, timeout_s: float = PYTHON_RUN_TIMEOUT_S) -> RunResult:
    """Run Python code in a fresh interpreter."""
    ran = _run_process(
        [sys.executable, "-c", code], timeout_s=timeout_s, cwd=None, doing="running"
    )
    return ran.to_run_result("run", compile_elapsed_s=None)


@dataclass(frozen=True)
class _ProcessOutcome:
    """What happened to one subprocess: it exited, timed out, or never started."""

    how: Literal["exited", "timed_out", "not_started"]
    returncode: int | None
    stdout: str
    stderr: str
    elapsed_s: float

    @property
    def succeeded(self) -> bool:
        return self.how == "exited" and self.returncode == 0

    def to_run_result(
        self, stage: Literal["run", "compile"], *, compile_elapsed_s: float | None
    ) -> RunResult:
        """Report this outcome as a RunResult for the given stage."""
        return RunResult(
            ok=self.succeeded,
            stage="timeout" if self.how == "timed_out" else stage,
            stdout=self.stdout,
            stderr=self.stderr,
            elapsed_s=self.elapsed_s,
            compile_elapsed_s=compile_elapsed_s,
        )


def _run_process(
    cmd: list[str], *, timeout_s: float, cwd: Path | None, doing: str
) -> _ProcessOutcome:
    """Run cmd, decode its output as UTF-8, and time it. Never raises."""
    started = time.perf_counter()
    try:
        done = subprocess.run(
            cmd,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            cwd=cwd,
        )
    except subprocess.TimeoutExpired as exc:
        message = f"\nTimed out after {exc.timeout}s while {doing}."
        return _ProcessOutcome(
            "timed_out",
            None,
            _decode(exc.stdout),
            _decode(exc.stderr) + message,
            time.perf_counter() - started,
        )
    except OSError as exc:
        return _ProcessOutcome("not_started", None, "", str(exc), time.perf_counter() - started)
    return _ProcessOutcome(
        "exited", done.returncode, done.stdout, done.stderr, time.perf_counter() - started
    )


def _decode(data: str | bytes | None) -> str:
    """Partial output from a timed-out process may be bytes, str or None."""
    if isinstance(data, bytes):
        return data.decode(errors="replace")
    return data or ""