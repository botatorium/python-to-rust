from importlib.resources import files


def load_problems() -> dict[str, str]:
    """Map file stem -> source text for every problem file, sorted by name."""
    problem_files = sorted(
        (
            entry
            for entry in files(__name__).iterdir()
            if entry.name.endswith(".py") and entry.name != "__init__.py"
        ),
        key=lambda entry: entry.name,
    )
    return {
        entry.name.removesuffix(".py"): entry.read_text(encoding="utf-8")
        for entry in problem_files
    }
