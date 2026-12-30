import ast
import sys

import pytest

from python_to_rust.problems import load_problems


def test_load_problems_returns_sorted_stems_without_init():
    problems = load_problems()
    names = list(problems)
    assert "max_subarray_sum" in names
    assert "__init__" not in names
    assert names == sorted(names)
    assert all(source.strip() for source in problems.values())


@pytest.mark.parametrize("name", list(load_problems()))
def test_loaded_problem_compiles_reports_timing_and_only_imports_stdlib(name):
    source = load_problems()[name]
    compile(source, name, "exec")
    assert "Execution Time:" in source, name
    for node in ast.walk(ast.parse(source, name)):
        if isinstance(node, ast.Import):
            modules = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{name}: relative import"
            modules = [(node.module or "").split(".")[0]]
        else:
            continue
        for module in modules:
            assert module in sys.stdlib_module_names, f"{name}: non-stdlib import {module}"
