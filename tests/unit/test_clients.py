import pytest

from python_to_rust import build_openai_api_client as clients


@pytest.fixture
def no_keys(monkeypatch):
    for var in clients.API_KEY_ENV_VARS:
        monkeypatch.setenv(var, "x")
        monkeypatch.delenv(var)


@pytest.mark.parametrize(
    ("builder", "var", "base_url"),
    [
        (
            clients.build_openai_api_client,
            "OPENAI_API_KEY",
            "https://api.openai.com/v1/",
        ),
        (clients.build_grok_api_client, "GROK_API_KEY", "https://api.x.ai/v1/"),
        (
            clients.build_groq_api_client,
            "GROQ_API_KEY",
            "https://api.groq.com/openai/v1/",
        ),
    ],
)
def test_client_builders_read_their_key_and_never_print_it(
    builder, var, base_url, no_keys, monkeypatch, capsys
):
    monkeypatch.setenv(var, "sk-secret-abcdef")
    client = builder()
    assert client.api_key == "sk-secret-abcdef"
    assert str(client.base_url) == base_url
    out = capsys.readouterr()
    assert out.out == "" and out.err == ""


@pytest.mark.parametrize(
    ("builder", "var"),
    [
        (clients.build_openai_api_client, "OPENAI_API_KEY"),
        (clients.build_grok_api_client, "GROK_API_KEY"),
        (clients.build_groq_api_client, "GROQ_API_KEY"),
    ],
)
def test_client_builders_raise_naming_the_missing_key(builder, var, no_keys):

    with pytest.raises(clients.MissingAPIKeyError, match=var):
        builder()


@pytest.mark.parametrize("blank", ["", " ", "   ", "\t\n"])
@pytest.mark.parametrize(
    "builder",
    [
        clients.build_openai_api_client,
        clients.build_grok_api_client,
        clients.build_groq_api_client,
    ],
)
def test_client_builders_treat_blank_keys_as_missing(
    builder, blank, no_keys, monkeypatch
):
    for var in clients.API_KEY_ENV_VARS:
        monkeypatch.setenv(var, blank)
    with pytest.raises(clients.MissingAPIKeyError):
        builder()


def test_client_builders_strip_whitespace_around_keys(no_keys, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "  sk-padded \n")
    assert clients.build_groq_api_client().api_key == "sk-padded"


def test_missing_api_key_error_is_a_runtime_error():
    assert issubclass(clients.MissingAPIKeyError, RuntimeError)


def test_grok_and_groq_never_borrow_the_openai_key(no_keys, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "openai-only")

    with pytest.raises(clients.MissingAPIKeyError):
        clients.build_grok_api_client()
    with pytest.raises(clients.MissingAPIKeyError):
        clients.build_groq_api_client()
