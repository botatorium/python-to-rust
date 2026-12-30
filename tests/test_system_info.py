import platform
import shutil
import subprocess

import pytest
from helpers import fake_rustc

from python_to_rust.system_info import retrieve_system_info, rust_toolchain_info


@pytest.mark.parametrize("rustc", ["installed", "missing", "fails"])
def test_retrieve_system_info_returns_os_cpu_and_rustc_version(
    tmp_path, monkeypatch, rustc
):
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    if rustc != "missing":
        fake_rustc(tmp_path)
    # Same lookup as the code under test, so Windows PATHEXT casing matches.
    compiler = shutil.which("rustc") or str(tmp_path / "rustc")
    if rustc == "missing":
        monkeypatch.setattr(shutil, "which", lambda name: None)

    def fake_check_output(cmd, **kwargs):
        if not isinstance(cmd, str) and cmd[0] == compiler:
            assert cmd == [compiler, "--version"]
            if rustc == "fails":
                raise FileNotFoundError(compiler)
            return "rustc 1.85.0 (4d91de4e4 2025-02-17)\nsecond line\n"
        return ""

    monkeypatch.setattr(subprocess, "check_output", fake_check_output)

    info = retrieve_system_info()

    assert set(info) == {"os", "cpu", "rustc"}
    assert info["os"]["system"] == platform.system()
    assert isinstance(info["cpu"], dict)
    expected = "rustc 1.85.0 (4d91de4e4 2025-02-17)" if rustc == "installed" else ""
    assert info["rustc"] == {"version": expected}
    assert rust_toolchain_info()["rustc"] == {
        "path": "" if rustc == "missing" else compiler,
        "version": expected,
    }
