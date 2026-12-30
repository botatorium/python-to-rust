from python_to_rust.problems import load_problems
from python_to_rust.runners import run_python


def test_load_problems_returns_sorted_stems_without_init():
    problems = load_problems()
    names = list(problems)
    assert "max_subarray_sum" in names
    assert "__init__" not in names
    assert names == sorted(names)
    assert all(source.strip() for source in problems.values())


def test_every_loaded_problem_runs_and_prints_a_result_before_timing():
    problems = load_problems()
    assert problems
    for name, source in problems.items():
        result = run_python(source)
        assert result.ok, f"{name}: {result.stderr}"
        lines = result.stdout.splitlines()
        timing = [i for i, line in enumerate(lines) if line.startswith("Execution Time:")]
        assert len(timing) == 1, f"{name}: {result.stdout!r}"
        before = [line for line in lines[: timing[0]] if line.strip()]
        assert before, f"{name}: no result line before the timing line"
