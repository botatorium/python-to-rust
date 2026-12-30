# ============================================================================
# results.py — what porting and running hand back to the UI
# Depends on: nothing in this package.
# ============================================================================

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class PortResult:
    """Outcome of asking a model to port Python to Rust. code is set only when ok."""

    status: Literal["ok", "truncated", "timeout", "error"]
    code: str
    detail: str = ""
    finish_reason: str | None = None


@dataclass(frozen=True)
class RunResult:
    """Outcome of compiling and running Rust, or of running Python."""

    ok: bool
    stage: Literal["run", "compile"]  # which phase the result is from
    stdout: str
    stderr: str
    elapsed_s: (
        float  # binary run time; compile time only if compile failed or timed out
    )
    compile_elapsed_s: float | None = None  # None for run_python
    timed_out: bool = False
