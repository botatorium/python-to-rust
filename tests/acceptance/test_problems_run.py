import pytest

from python_to_rust.problems import load_problems
from python_to_rust.runners import PYTHON_RUN_TIMEOUT_S, run_python

# The slowest problem, max_subarray_sum, takes about 35 seconds.

EXPECTED_RESULTS: dict[str, list[str]] = {
    "all_pairs_shortest_paths": [
        "All-Pairs Shortest Paths Checksum (450 vertices): 783912"
    ],
    "fibonacci": ["Fibonacci(38): 39088169"],
    "kth_smallest": ["Total K-th Smallest (20 runs): -4262"],
    "matrix_multiply": ["Matrix Product Checksum (400x400): 213609"],
    "max_subarray_sum": ["Total Maximum Subarray Sum (20 runs): 10980"],
}

PROBLEMS = load_problems()


@pytest.mark.parametrize("name", list(PROBLEMS))
def test_problem_runs_and_prints_expected_result(name):
    filename = f"{name}.py"
    assert name in EXPECTED_RESULTS, f"No expected result recorded for {filename}"

    res = run_python(PROBLEMS[name], timeout_s=PYTHON_RUN_TIMEOUT_S)
    assert res.ok, f"{filename} failed (timed_out={res.timed_out}): {res.stderr}"

    lines = res.stdout.splitlines()
    timing = [i for i, line in enumerate(lines) if line.startswith("Execution Time:")]
    assert len(timing) == 1, (
        f"{filename}: expected exactly one 'Execution Time:' line, got {len(timing)}"
    )
    assert any(line.strip() for line in lines[: timing[0]]), (
        f"{filename}: expected a result line before 'Execution Time:'"
    )

    results = [line for i, line in enumerate(lines) if i != timing[0]]
    assert results == EXPECTED_RESULTS[name], f"{filename}: unexpected result"
