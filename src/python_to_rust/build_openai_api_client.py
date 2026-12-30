from __future__ import annotations

import os
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from openai import OpenAI

PROVIDER_KEY_VARS = {
    "openai": "OPENAI_API_KEY",
    "grok": "GROK_API_KEY",
    "groq": "GROQ_API_KEY",
}
API_KEY_ENV_VARS = tuple(PROVIDER_KEY_VARS.values())


class MissingAPIKeyError(RuntimeError):
    """Raised when a provider's API key env var is unset or blank."""


def _client(env_var: str, base_url: str | None = None) -> OpenAI:
    from openai import OpenAI

    api_key = (os.getenv(env_var) or "").strip()
    if not api_key:
        raise MissingAPIKeyError(f"{env_var} is not set")
    return OpenAI(api_key=api_key, base_url=base_url)


def build_grok_api_client() -> OpenAI:
    return _client(PROVIDER_KEY_VARS["grok"], "https://api.x.ai/v1")


def build_groq_api_client() -> OpenAI:
    return _client(PROVIDER_KEY_VARS["groq"], "https://api.groq.com/openai/v1")


def build_openai_api_client() -> OpenAI:
    return _client(PROVIDER_KEY_VARS["openai"])
