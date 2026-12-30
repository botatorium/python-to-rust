import os

from openai import OpenAI

API_KEY_ENV_VARS = ("OPENAI_API_KEY", "GROK_API_KEY", "GROQ_API_KEY")


class MissingAPIKeyError(RuntimeError):
    """Raised when a provider's API key env var is unset or blank."""


def _client(env_var: str, base_url: str | None = None) -> OpenAI:
    api_key = (os.getenv(env_var) or "").strip()
    if not api_key:
        raise MissingAPIKeyError(f"{env_var} is not set")
    return OpenAI(api_key=api_key, base_url=base_url)


def build_grok_api_client() -> OpenAI:
    return _client(API_KEY_ENV_VARS[1], "https://api.x.ai/v1")


def build_groq_api_client() -> OpenAI:
    return _client(API_KEY_ENV_VARS[2], "https://api.groq.com/openai/v1")


def build_openai_api_client() -> OpenAI:
    return _client(API_KEY_ENV_VARS[0])
