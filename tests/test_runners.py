import contextlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from helpers import needs_rustc, posix_only

from python_to_rust import runners
from python_to_rust.results import RunResult
from python_to_rust.runners import compile_and_run, run_python
from python_to_rust.toolchain import Toolchain, resolve_toolchain


class FakeRun:
    """Replaces subprocess.run in runners. Each step is a CompletedProcess or an exception."""

    def __init__(self, *steps):
        self.steps = list(steps)
        self.calls: list[tuple[list[str], dict]] = []

    def __call__(self, cmd, **kw):
        self.calls.append((cmd, kw))
        step = self.steps.pop(0)
        if isinstance(step, BaseException):
            raise step
        return step


def done(rc=0, out="", err=""):
    return subprocess.CompletedProcess([], rc, out, err)


TC = Toolchain(rustc=Path("/x/rustc"))


def test_compile_error_stage_compile(monkeypatch):
    fake = FakeRun(done(1, "", "error[E0425]"))
    monkeypatch.setattr(runners, "_spawn", fake)
    res = compile_and_run("bad", TC)
    assert (res.ok, res.stage, res.stderr) == (False, "compile", "error[E0425]")
    assert len(fake.calls) == 1  # never runs a binary that was not built


def test_compile_timeout_decodes_bytes(monkeypatch):
    exc = subprocess.TimeoutExpired("rustc", 3, output=b"out", stderr=b"err")
    monkeypatch.setattr(runners, "_spawn", FakeRun(exc))
    res = compile_and_run("x", TC, timeout_s=30, compile_timeout_s=3)
    assert (res.ok, res.stage, res.timed_out, res.stdout) == (
        False,
        "compile",
        True,
        "out",
    )
    assert res.stderr.startswith("err")
    assert "compiling" in res.stderr


def test_run_timeout_with_none_output(monkeypatch):
    exc = subprocess.TimeoutExpired("main", 2)
    monkeypatch.setattr(runners, "_spawn", FakeRun(done(), exc))
    res = compile_and_run("x", TC, timeout_s=2)
    assert (res.ok, res.stage, res.timed_out, res.stdout) == (False, "run", True, "")
    assert "running" in res.stderr


def test_run_nonzero_exit(monkeypatch):
    monkeypatch.setattr(
        runners, "_spawn", FakeRun(done(), done(101, "partial", "panicked"))
    )
    res = compile_and_run("x", TC)
    assert (res.ok, res.stage, res.stdout, res.stderr) == (
        False,
        "run",
        "partial",
        "panicked",
    )


def test_run_success_and_timeouts_are_passed(monkeypatch):
    fake = FakeRun(done(), done(0, "ok\n"))
    monkeypatch.setattr(runners, "_spawn", fake)
    res = compile_and_run("x", TC, timeout_s=9, compile_timeout_s=4)
    assert (res.ok, res.stage, res.stdout) == (True, "run", "ok\n")
    assert res.elapsed_s >= 0
    assert [kw["timeout"] for _, kw in fake.calls] == [4, 9]


def test_compile_timeout_defaults_to_timeout_s(monkeypatch):
    fake = FakeRun(done(), done())
    monkeypatch.setattr(runners, "_spawn", fake)
    compile_and_run("x", TC, timeout_s=11)
    assert [kw["timeout"] for _, kw in fake.calls] == [11, 11]


def test_run_process_hides_api_keys_from_child(monkeypatch):
    key_vars = ("OPENAI_API_KEY", "GROK_API_KEY", "GROQ_API_KEY")
    for var in key_vars:
        monkeypatch.setenv(var, "sk-test-sentinel")
    probe = f"import os; print([v for v in {key_vars!r} if v in os.environ])"

    outcome = runners._run_process(
        [sys.executable, "-c", probe], timeout_s=10, cwd=None, doing="probing env"
    )

    assert outcome.how == "exited"
    assert outcome.stdout.strip() == "[]"


def test_run_process_timeout_does_not_wait_for_grandchildren(tmp_path):
    # In child, the explicit `stdout=sys.stdout` is what makes the grandchild inherit the pipe handle on Windows.
    pidfile = tmp_path / "grandchild.pid"
    child = (
        "import pathlib, subprocess, sys, time\n"
        "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(15)'],\n"
        "                     stdout=sys.stdout, stderr=sys.stderr)\n"
        f"pathlib.Path({str(pidfile)!r}).write_text(str(p.pid))\n"
        "time.sleep(30)\n"
    )
    try:
        outcome = runners._run_process(
            [sys.executable, "-c", child],
            timeout_s=2,
            cwd=None,
            doing="testing timeout",
        )
        assert outcome.how == "timed_out"
        assert outcome.elapsed_s < 10, (
            f"hung {outcome.elapsed_s:.1f}s on the grandchild's pipe"
        )
    finally:
        with contextlib.suppress(FileNotFoundError, ValueError, OSError):
            os.kill(int(pidfile.read_text()), 9)


@pytest.mark.parametrize("suffix", ["", ".exe"])
def test_uses_temp_dir_and_cleans_it_up(suffix, monkeypatch, tmp_path):
    tc = Toolchain(rustc=Path("/x/rustc"), exe_suffix=suffix)
    fake = FakeRun(done(), done())
    monkeypatch.setattr(runners, "_spawn", fake)
    monkeypatch.chdir(tmp_path)
    seen: dict = {}

    def spy(cmd, **kw):
        if "src" not in seen:
            seen["src"] = Path(cmd[1])
            seen["src_text"] = seen["src"].read_text()
        return fake(cmd, **kw)

    monkeypatch.setattr(runners, "_spawn", spy)
    compile_and_run("fn main() {}", tc)
    compile_cmd, run_cmd = fake.calls[0][0], fake.calls[1][0]
    assert seen["src"].name == "main.rs"
    assert seen["src_text"] == "fn main() {}"
    assert compile_cmd[-1] == run_cmd[0]
    assert Path(run_cmd[0]).name == f"main{suffix}"
    assert not seen["src"].parent.exists()  # removed afterwards
    assert not seen["src"].is_relative_to(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_missing_rustc_binary_is_a_compile_failure():
    tc = Toolchain(rustc=Path("/does/not/exist/rustc"))
    res = compile_and_run("fn main() {}", tc)
    assert (res.ok, res.stage) == (False, "compile")
    assert res.stderr


@needs_rustc
def test_real_rustc_compiles_and_runs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    tc = resolve_toolchain({})
    res = compile_and_run('fn main() { println!("ok"); }', tc, timeout_s=120)
    assert (res.ok, res.stage, res.stdout.strip()) == (True, "run", "ok")
    assert res.elapsed_s > 0
    assert list(tmp_path.iterdir()) == []


@needs_rustc
def test_real_rustc_compile_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    res = compile_and_run("fn main() { nope(); }", resolve_toolchain({}), timeout_s=120)
    assert (res.ok, res.stage) == (False, "compile")
    assert "nope" in res.stderr
    assert list(tmp_path.iterdir()) == []


@needs_rustc
def test_real_rustc_runtime_panic_and_infinite_loop():
    tc = resolve_toolchain({})
    panic = compile_and_run('fn main() { panic!("boom"); }', tc, timeout_s=120)
    assert (panic.ok, panic.stage) == (False, "run")
    assert "boom" in panic.stderr
    spin = compile_and_run(
        "fn main() { loop {} }", tc, timeout_s=1, compile_timeout_s=120
    )
    assert (spin.ok, spin.stage, spin.timed_out) == (False, "run", True)
    assert spin.elapsed_s < 60


@posix_only
def test_real_subprocess_with_fake_rustc_script(tmp_path):
    """No real rustc needed: a shell script stands in for rustc and the built binary."""
    script = tmp_path / "fakerustc"
    script.write_text(
        "#!/bin/sh\nfor a; do last=$a; done\n"
        'printf "#!/bin/sh\\necho built-by-fake\\n" > "$last"; chmod +x "$last"\n'
    )
    script.chmod(0o755)
    res = compile_and_run("ignored", Toolchain(rustc=script))
    assert (res.ok, res.stage, res.stdout.strip()) == (True, "run", "built-by-fake")

    slow = tmp_path / "slowrustc"
    slow.write_text(
        "#!/bin/sh\nfor a; do last=$a; done\n"
        'printf "#!/bin/sh\\nsleep 30\\n" > "$last"; chmod +x "$last"\n'
    )
    slow.chmod(0o755)
    res = compile_and_run(
        "ignored", Toolchain(rustc=slow), timeout_s=0.5, compile_timeout_s=10
    )
    assert (res.ok, res.stage, res.timed_out) == (False, "run", True)


# --- run_python --------------------------------------------------------------


def test_run_python_ok_and_does_not_touch_parent_stdout(capsys):
    before = sys.stdout
    res = run_python("print('hi')")
    assert sys.stdout is before
    assert isinstance(res, RunResult)
    assert (res.ok, res.stage, res.stdout, res.stderr) == (True, "run", "hi\n", "")
    assert res.elapsed_s > 0
    assert capsys.readouterr().out == ""


def test_run_python_does_not_write_into_callers_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    res = run_python("open('stray.txt', 'w').write('x')")
    assert res.ok
    assert not (tmp_path / "stray.txt").exists()


def test_run_python_handles_scripts_longer_than_windows_command_line():
    code = "x = 0\n" + "x += 1\n" * 6000 + "print(x)\n"  # ~42K chars
    res = run_python(code)
    assert (res.ok, res.stdout) == (True, "6000\n")


def test_run_python_runtime_error():
    res = run_python("import sys\nprint('a')\nraise ValueError('bad')")
    assert (res.ok, res.stage, res.stdout) == (False, "run", "a\n")
    assert "ValueError: bad" in res.stderr


def test_run_python_nonzero_exit_and_syntax_error():
    assert run_python("raise SystemExit(3)").ok is False
    res = run_python("def (")
    assert (res.ok, res.stage) == (False, "run")
    assert "SyntaxError" in res.stderr


def test_run_python_timeout_keeps_partial_output():
    res = run_python(
        "import time\nprint('start', flush=True)\ntime.sleep(30)", timeout_s=1
    )
    assert (res.ok, res.stage, res.timed_out) == (False, "run", True)
    assert res.stdout == "start\n"
    assert res.elapsed_s < 20


def test_run_python_cannot_mutate_parent_state():
    run_python("import sys; sys.stdout = None; import os; os.environ['LEAK'] = '1'")
    assert sys.stdout is not None
    assert "LEAK" not in os.environ


# --- timing: compile_elapsed_s vs elapsed_s ------------------------------------


def test_timing_compile_error_reports_compile_time_in_both_fields(monkeypatch):
    clock = iter([10.0, 10.5, 99.0])
    monkeypatch.setattr(runners.time, "perf_counter", lambda: next(clock))
    monkeypatch.setattr(runners, "_spawn", FakeRun(done(1, "", "bad")))
    res = compile_and_run("x", TC)
    assert res.stage == "compile"
    assert res.elapsed_s == res.compile_elapsed_s == 0.5


def test_timing_compile_timeout_reports_compile_time_in_both_fields(monkeypatch):
    clock = iter([10.0, 13.0, 99.0])
    monkeypatch.setattr(runners.time, "perf_counter", lambda: next(clock))
    exc = subprocess.TimeoutExpired("rustc", 3)
    monkeypatch.setattr(runners, "_spawn", FakeRun(exc))
    res = compile_and_run("x", TC)
    assert (res.stage, res.timed_out) == ("compile", True)
    assert res.elapsed_s == res.compile_elapsed_s == 3.0


@pytest.mark.parametrize(
    ("step", "ok", "stage", "timed_out"),
    [
        (done(0, "o"), True, "run", False),
        (done(101, "", "panic"), False, "run", False),
        (subprocess.TimeoutExpired("main", 2), False, "run", True),
    ],
    ids=["ok", "error", "run-timeout"],
)
def test_timing_run_stage_splits_compile_and_run(
    step, ok, stage, timed_out, monkeypatch
):
    # compile_started, compile_done, run_started, run_done
    clock = iter([100.0, 107.0, 107.0, 107.25, 999.0])
    monkeypatch.setattr(runners.time, "perf_counter", lambda: next(clock))
    monkeypatch.setattr(runners, "_spawn", FakeRun(done(), step))
    res = compile_and_run("x", TC)
    assert (res.ok, res.stage, res.timed_out) == (ok, stage, timed_out)
    assert res.compile_elapsed_s == 7.0
    assert res.elapsed_s == 0.25


def test_run_python_has_no_compile_time():
    res = run_python("print(1)")
    assert res.compile_elapsed_s is None
    assert res.elapsed_s > 0
    slow = run_python("import time; time.sleep(30)", timeout_s=0.5)
    assert (slow.stage, slow.timed_out) == ("run", True)
    assert slow.compile_elapsed_s is None


def test_run_result_compile_elapsed_defaults_to_none():
    assert RunResult(True, "run", "", "", 1.0).compile_elapsed_s is None


@needs_rustc
def test_real_rustc_elapsed_is_run_time_not_compile_time(capsys):
    code = 'fn main() { println!("ok"); }'
    res = compile_and_run(code, resolve_toolchain({}), timeout_s=120)
    assert (res.ok, res.stdout.strip()) == (True, "ok")
    assert res.compile_elapsed_s is not None
    with capsys.disabled():
        print(
            f"\n[measured] real rustc: compile_elapsed_s={res.compile_elapsed_s:.3f} "
            f"elapsed_s={res.elapsed_s:.4f}"
        )


@needs_rustc
def test_real_rustc_run_timeout_keeps_compile_time():
    res = compile_and_run(
        "fn main() { loop {} }",
        resolve_toolchain({}),
        timeout_s=1,
        compile_timeout_s=120,
    )
    assert (res.stage, res.timed_out) == ("run", True)
    assert res.compile_elapsed_s is not None and res.compile_elapsed_s > 0
    assert res.elapsed_s > 0.9


# --- UTF-8 subprocess decoding ---------------------------------------------------


def test_all_subprocess_calls_decode_as_utf8_with_replace(monkeypatch):
    fake = FakeRun(done(), done(0, "o"))
    monkeypatch.setattr(runners, "_spawn", fake)
    compile_and_run("x", TC)
    py = FakeRun(done(0, "o"))
    monkeypatch.setattr(runners, "_spawn", py)
    run_python("print(1)")
    for _, kw in fake.calls + py.calls:
        assert kw["encoding"] == "utf-8"
        assert kw["errors"] == "replace"


def test_run_python_survives_non_utf8_and_non_ascii_output():
    res = run_python("import sys; sys.stdout.buffer.write('café '.encode() + b'\\xff')")
    assert res.ok
    assert res.stdout == "café \ufffd"


@posix_only
def test_compile_diagnostics_and_program_output_with_odd_bytes(tmp_path):
    bad = tmp_path / "badrustc"
    bad.write_text("#!/bin/sh\nprintf 'error: caf\\303\\251 \\377' >&2\nexit 1\n")
    bad.chmod(0o755)
    res = compile_and_run("x", Toolchain(rustc=bad))
    assert (res.stage, res.stderr) == ("compile", "error: café \ufffd")

    good = tmp_path / "goodrustc"
    good.write_text(
        "#!/bin/sh\nfor a; do last=$a; done\n"
        'printf "#!/bin/sh\\nprintf \'caf\\\\303\\\\251 \\\\377\'\\n" > "$last"; chmod +x "$last"\n'
    )
    good.chmod(0o755)
    res = compile_and_run("x", Toolchain(rustc=good))
    assert (res.ok, res.stdout) == (True, "café \ufffd")


# --- temp dir cleanup errors ---------------------------------------------------


def test_temp_dir_cleanup_failure_does_not_fail_the_run(monkeypatch):
    """Windows Defender can hold files open; a failed cleanup must not turn ok into a crash."""
    real_rmtree = shutil.rmtree

    def locked(path, *args, onexc=None, **kwargs):
        onexc(os.rmdir, path, OSError("file in use"))
        real_rmtree(path)

    monkeypatch.setattr(shutil, "rmtree", locked)
    monkeypatch.setattr(runners, "_spawn", FakeRun(done(), done(0, "ok\n")))
    res = compile_and_run("x", TC)
    assert (res.ok, res.stdout) == (True, "ok\n")


def test_run_python_default_timeout_is_300_seconds(monkeypatch):
    fake = FakeRun(done(0, "1\n"))
    monkeypatch.setattr(runners, "_spawn", fake)
    assert run_python("print(1)").ok is True
    assert fake.calls[0][1]["timeout"] == 300.0
    assert runners.PYTHON_RUN_TIMEOUT_S == 300.0
