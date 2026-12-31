import shutil
import sys
from pathlib import Path

import pytest
from helpers import fake_rustc

from python_to_rust.toolchain import (
    RELEASE_FLAGS,
    Toolchain,
    ToolchainError,
    resolve_toolchain,
)


def test_resolve_prefers_rust_info_path_over_path_env(tmp_path, monkeypatch):
    reported = fake_rustc(tmp_path)
    other = tmp_path / "bin"
    other.mkdir()
    shutil.copy(reported, other / reported.name)
    (other / reported.name).chmod(0o755)
    monkeypatch.setenv("PATH", str(other))
    tc = resolve_toolchain({"rustc": {"path": str(reported)}})
    assert tc.rustc == reported


def test_resolve_falls_back_to_path_env(tmp_path, monkeypatch):
    rustc = fake_rustc(tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert resolve_toolchain({}).rustc == Path(shutil.which("rustc"))
    assert resolve_toolchain(None).rustc == rustc


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "not a mapping",
        {},
        {"rustc": None},
        {"rustc": "x"},
        {"rustc": {}},
        {"rustc": {"path": None}},
        {"rustc": {"path": ""}},
        {"rustc": {"path": "   "}},
        {"rustc": {"path": 7}},
        {"rustc": {"path": "/definitely/not/here/rustc"}},
    ],
)
def test_resolve_ignores_unusable_rust_info(bad, tmp_path, monkeypatch):
    rustc = fake_rustc(tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert resolve_toolchain(bad).rustc == rustc


def test_resolve_rejects_directory_as_rustc(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "")
    with pytest.raises(ToolchainError):
        resolve_toolchain({"rustc": {"path": str(tmp_path)}})


def test_resolve_raises_with_install_pointer_when_nothing_found(monkeypatch):
    monkeypatch.setenv("PATH", "")
    with pytest.raises(ToolchainError, match=r"https://rustup\.rs"):
        resolve_toolchain({})


def test_toolchain_error_is_runtime_error():
    assert issubclass(ToolchainError, RuntimeError)


@pytest.mark.parametrize(
    ("platform", "suffix"), [("win32", ".exe"), ("linux", ""), ("darwin", "")]
)
def test_exe_suffix_by_platform(platform, suffix, tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    fake_rustc(tmp_path)
    assert resolve_toolchain({}, platform=platform).exe_suffix == suffix


def test_exe_suffix_defaults_to_sys_platform(tmp_path, monkeypatch):
    fake_rustc(tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path))
    expected = ".exe" if sys.platform == "win32" else ""
    assert resolve_toolchain({}).exe_suffix == expected


def test_toolchain_commands():
    tc = Toolchain(rustc=Path("/x/rustc"))
    cmd = tc.compile_cmd(Path("a.rs"), Path("a.out"))
    assert cmd == [str(Path("/x/rustc")), "a.rs", *RELEASE_FLAGS, "-o", "a.out"]
    assert tc.run_cmd(Path("a.out")) == ["a.out"]
    assert "opt-level=3" in cmd and "panic=abort" in cmd
