import sys
import types

from python_to_rust import models
from python_to_rust.build_openai_api_client import MissingAPIKeyError
from python_to_rust.runtime import build_runtime
from python_to_rust.toolchain import ToolchainError

import pytest

from helpers import build, client, factories, fake_rustc, RUSTC_NAME

def test_default_specs_reasoning_effort():
    by_id = {s.id: s for s in models.DEFAULT_SPECS}
    assert list(by_id) == ["gpt-6.1-sol", "grok-4", "openai/gpt-oss-120b"]
    assert by_id["gpt-6.1-sol"].reasoning_effort == "high"
    assert by_id["grok-4"].reasoning_effort is None
    assert by_id["openai/gpt-oss-120b"].reasoning_effort is None


def test_build_runtime_registers_all_configured(tmp_path, monkeypatch):
    o, g, q = client(), client(), client()
    rt = build(tmp_path, monkeypatch, openai=o, grok=g, groq=q)
    assert rt.model_ids == ["gpt-6.1-sol", "grok-4", "openai/gpt-oss-120b"]
    assert rt.models.get("gpt-6.1-sol").client is o
    assert rt.models.get("grok-4").client is g
    assert rt.models.get("openai/gpt-oss-120b").client is q
    assert rt.models.get("openai/gpt-oss-120b").spec.reasoning_effort is None
    assert rt.system_info == {"os": "test"}
    assert rt.toolchain.rustc == tmp_path / RUSTC_NAME


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch, tmp_path_factory):
    """No API keys in the environment and an empty cwd, so no stray .env is found."""
    for var in models.API_KEY_ENV_VARS:
        monkeypatch.setenv(var, "x")
        monkeypatch.delenv(var)
    # Not tmp_path: on Windows, shutil.which() looks in the current folder first.
    monkeypatch.chdir(tmp_path_factory.mktemp("cwd"))

@pytest.mark.parametrize(
    "unconfigured",
    [MissingAPIKeyError("missing key"), None, client(api_key=None), client(api_key="")],
    ids=["raises", "none", "key-none", "key-empty"],
)
def test_build_runtime_skips_unconfigured_provider(unconfigured, tmp_path, monkeypatch):
    rt = build(tmp_path, monkeypatch, openai=unconfigured, grok=client(), groq=client())
    assert rt.model_ids == ["grok-4", "openai/gpt-oss-120b"]


def test_build_runtime_single_provider(tmp_path, monkeypatch):
    rt = build(tmp_path, monkeypatch, openai=None, grok=None, groq=client())
    assert rt.model_ids == ["openai/gpt-oss-120b"]


def test_build_runtime_client_without_api_key_attribute_counts_as_configured(
    tmp_path, monkeypatch
):
    rt = build(tmp_path, monkeypatch, openai=object(), grok=None, groq=None)
    assert rt.model_ids == ["gpt-6.1-sol"]


def test_build_runtime_with_no_configured_provider_fails_loudly(tmp_path, monkeypatch):
    with pytest.raises(RuntimeError, match="No model API key"):
        build(tmp_path, monkeypatch, openai=None, grok=MissingAPIKeyError("x"), groq=client(api_key=""))


def test_build_runtime_missing_rustc_raises_toolchain_error(monkeypatch):
    monkeypatch.setenv("PATH", "")
    with pytest.raises(ToolchainError):
        build_runtime(
            client_factories=factories(openai=client()),
            system_info_fn=lambda: "info",
            rust_info_fn=lambda: None,
        )


def test_build_runtime_passes_rust_info_to_resolver(tmp_path, monkeypatch):
    reported = fake_rustc(tmp_path)
    monkeypatch.setenv("PATH", "")
    rt = build_runtime(
        client_factories=factories(openai=client()),
        system_info_fn=lambda: "info",
        rust_info_fn=lambda: {"rustc": {"path": str(reported)}},
        platform="win32",
    )
    assert rt.toolchain.rustc == reported
    assert rt.toolchain.exe_suffix == ".exe"


def test_build_runtime_lazy_relative_imports_wire_to_sibling_modules(
    tmp_path, monkeypatch
):
    """build_runtime's lazy imports find build_openai_api_client and system_info."""
    fake_rustc(tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path))
    calls: list[str] = []

    def mod(name: str, **attrs):
        m = types.ModuleType(name)
        m.__dict__.update(attrs)
        monkeypatch.setitem(sys.modules, name, m)

    mod(
        "python_to_rust.build_openai_api_client",
        MissingAPIKeyError=MissingAPIKeyError,
        build_openai_api_client=lambda: calls.append("openai") or client(),
        build_grok_api_client=lambda: calls.append("grok") or None,
        build_groq_api_client=lambda: calls.append("groq") or client(),
    )
    mod(
        "python_to_rust.system_info",
        retrieve_system_info=lambda: calls.append("sys") or {"os": "fake"},
        rust_toolchain_info=lambda: calls.append("rust") or {},
    )

    rt = build_runtime(load_env=False)
    assert rt.model_ids == ["gpt-6.1-sol", "openai/gpt-oss-120b"]
    assert rt.system_info == {"os": "fake"}
    assert sorted(calls) == ["grok", "groq", "openai", "rust", "sys"]


# --- env loading and the missing-key error -----------------------------------


def _real_factories_runtime(tmp_path, monkeypatch, **kw):
    fake_rustc(tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path))
    return build_runtime(
        system_info_fn=lambda: "info", rust_info_fn=lambda: {}, **kw
    )


def test_build_runtime_dotenv_beats_stale_environment_key(tmp_path, monkeypatch):
    project = tmp_path / "project"
    (project / "sub").mkdir(parents=True)
    (project / ".env").write_text("GROQ_API_KEY=from-file\nGROK_API_KEY=rotated\n")
    monkeypatch.chdir(project / "sub")  # find_dotenv(usecwd=True) walks up from cwd
    monkeypatch.setenv("GROK_API_KEY", "stale")
    rt = _real_factories_runtime(tmp_path, monkeypatch)
    assert rt.model_ids == ["grok-4", "openai/gpt-oss-120b"]
    assert rt.models.get("grok-4").client.api_key == "rotated"
    assert rt.models.get("openai/gpt-oss-120b").client.api_key == "from-file"


def test_build_runtime_without_dotenv_file_loads_nothing(tmp_path, monkeypatch):
    import dotenv

    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: pytest.fail("called"))
    monkeypatch.setenv("GROQ_API_KEY", "k")
    assert _real_factories_runtime(tmp_path, monkeypatch).model_ids == ["openai/gpt-oss-120b"]


def test_build_runtime_load_env_false_skips_dotenv(tmp_path, monkeypatch):
    import dotenv

    def boom(*a, **k):
        raise AssertionError("load_dotenv called")

    monkeypatch.setattr(dotenv, "load_dotenv", boom)
    monkeypatch.setenv("GROQ_API_KEY", "k")
    rt = _real_factories_runtime(tmp_path, monkeypatch, load_env=False)
    assert rt.model_ids == ["openai/gpt-oss-120b"]


def test_build_runtime_does_not_load_dotenv_for_injected_factories(tmp_path, monkeypatch):
    import dotenv

    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: pytest.fail("called"))
    build(tmp_path, monkeypatch, openai=client())


def test_build_runtime_without_keys_names_all_three_env_vars(tmp_path, monkeypatch):
    with pytest.raises(RuntimeError) as info:
        _real_factories_runtime(tmp_path, monkeypatch)
    for var in ("OPENAI_API_KEY", "GROK_API_KEY", "GROQ_API_KEY"):
        assert var in str(info.value)


def test_injected_factories_error_also_names_env_vars(tmp_path, monkeypatch):
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY.*GROK_API_KEY.*GROQ_API_KEY"):
        build(tmp_path, monkeypatch, openai=None)

@pytest.mark.parametrize(
    "exc", [ValueError("bad config"), RuntimeError("sdk broke"), ImportError("x"), KeyError("k")]
)
def test_other_factory_errors_propagate_instead_of_looking_like_missing_keys(
    exc, tmp_path, monkeypatch
):
    with pytest.raises(type(exc)) as info:
        build(tmp_path, monkeypatch, openai=exc, grok=client(), groq=client())
    assert info.value is exc


def test_real_factories_propagate_sdk_errors(tmp_path, monkeypatch):
    import python_to_rust.build_openai_api_client as mod

    def broken(*a, **k):
        raise ValueError("sdk broke")

    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setattr(mod, "OpenAI", broken)
    with pytest.raises(ValueError, match="sdk broke"):
        _real_factories_runtime(tmp_path, monkeypatch)