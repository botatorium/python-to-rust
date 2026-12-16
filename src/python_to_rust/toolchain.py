# ============================================================================
# toolchain.py — find rustc and build the compile and run commands
# Depends on: nothing in this package.
# ============================================================================

import shutil
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

LANGUAGE = "Rust"
SOURCE_EXTENSION = "rs"
RUSTUP_URL = "https://rustup.rs"

RELEASE_FLAGS: tuple[str, ...] = (
    "-C",
    "opt-level=3",
    "-C",
    "lto=fat",
    "-C",
    "codegen-units=1",
    "-C",
    "target-cpu=native",
    "-C",
    "panic=abort",
)


class ToolchainError(RuntimeError):
    """Raised when no usable rustc binary is found."""


@dataclass(frozen=True)
class Toolchain:
    """A rustc binary plus the flags used to compile with it."""

    rustc: Path
    compile_flags: tuple[str, ...] = RELEASE_FLAGS
    exe_suffix: str = ""  # ".exe" when sys.platform == "win32", else ""

    def compile_cmd(self, src: Path, out: Path) -> list[str]:
        return [str(self.rustc), str(src), *self.compile_flags, "-o", str(out)]

    def run_cmd(self, out: Path) -> list[str]:
        return [str(out)]


def resolve_toolchain(
    rust_info: Mapping[str, Any] | None = None, *, platform: str | None = None
) -> Toolchain:
    """Find rustc: rust_info["rustc"]["path"] first, then PATH."""
    for candidate in _rustc_candidates(rust_info):
        if Path(candidate).is_file():
            suffix = ".exe" if (platform or sys.platform) == "win32" else ""
            return Toolchain(rustc=Path(candidate), exe_suffix=suffix)
    raise ToolchainError(f"rustc not found. Install the Rust toolchain: {RUSTUP_URL}")


def _rustc_candidates(rust_info: Mapping[str, Any] | None) -> list[str]:
    """Paths to try, best first: the one system_info reported, then PATH."""
    candidates: list[str] = []
    rustc_info = rust_info.get("rustc") if isinstance(rust_info, Mapping) else None
    reported = rustc_info.get("path") if isinstance(rustc_info, Mapping) else None
    if isinstance(reported, str) and reported.strip():
        candidates.append(reported.strip())
    if on_path := shutil.which("rustc"):
        candidates.append(on_path)
    return candidates
