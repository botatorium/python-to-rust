from helpers import needs_rustc

from python_to_rust.runners import compile_and_run
from python_to_rust.toolchain import resolve_toolchain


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
