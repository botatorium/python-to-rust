import shutil
import sys

import pytest

SKIP_RULES = {
    "needs_rustc": pytest.mark.skipif(
        shutil.which("rustc") is None, reason="rustc not installed"
    ),
    "posix_only": pytest.mark.skipif(sys.platform == "win32", reason="uses sh scripts"),
}


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        for name, skip in SKIP_RULES.items():
            if item.get_closest_marker(name):
                item.add_marker(skip)
