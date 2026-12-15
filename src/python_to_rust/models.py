# ============================================================================
# models.py — which models can be used, and the API client behind each one
# Depends on: nothing in this package at import time.
# ============================================================================

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

API_KEY_ENV_VARS = ("OPENAI_API_KEY", "GROK_API_KEY", "GROQ_API_KEY")


@dataclass(frozen=True)
class ModelSpec:
    """Static settings for one model. provider picks which API client serves it."""

    id: str
    provider: str
    reasoning_effort: str | None = None
    timeout_s: float = 120.0
    max_tokens: int = 8192
    max_tokens_param: Literal["max_tokens", "max_completion_tokens"] = "max_tokens"

    def request_options(self) -> dict[str, Any]:
        """Keyword arguments for chat.completions.create, beyond model and messages."""
        options: dict[str, Any] = {
            "timeout": self.timeout_s,
            self.max_tokens_param: self.max_tokens,
        }
        if self.reasoning_effort is not None:
            options["reasoning_effort"] = self.reasoning_effort
        return options


DEFAULT_SPECS: tuple[ModelSpec, ...] = (
    ModelSpec(
        id="gpt-6.1-sol",
        provider="openai",
        reasoning_effort="high",
        max_tokens_param="max_completion_tokens",
    ),
    ModelSpec(id="grok-4", provider="grok"),
    ModelSpec(id="openai/gpt-oss-120b", provider="groq"),
)


@dataclass(frozen=True)
class RegisteredModel:
    """A model that can be called right now: its spec and a configured client."""

    spec: ModelSpec
    client: Any


@dataclass(frozen=True)
class ModelRegistry:
    """The models whose provider has an API key, in DEFAULT_SPECS order."""

    models: Mapping[str, RegisteredModel]

    @property
    def ids(self) -> list[str]:
        return list(self.models)

    def get(self, model_id: str) -> RegisteredModel | None:
        return self.models.get(model_id)


def load_model_registry(
    *,
    client_factories: Mapping[str, Callable[[], Any]] | None = None,
    specs: tuple[ModelSpec, ...] = DEFAULT_SPECS,
    load_env: bool = True,
) -> ModelRegistry:
    """Build one client per provider and keep the models whose client is configured.

    With the default client factories, a .env file is loaded first (load_env=True);
    variables already in the shell win over it.
    """
    from .build_openai_api_client import (
        MissingAPIKeyError,
        build_grok_api_client,
        build_groq_api_client,
        build_openai_api_client,
    )

    if client_factories is None:
        if load_env:
            _load_dotenv_from_cwd()
        client_factories = {
            "openai": build_openai_api_client,
            "grok": build_grok_api_client,
            "groq": build_groq_api_client,
        }

    clients: dict[str, Any] = {}
    for provider, factory in client_factories.items():
        try:
            client = factory()
        except MissingAPIKeyError:
            continue
        if _is_configured(client):
            clients[provider] = client

    models = {
        spec.id: RegisteredModel(spec, clients[spec.provider])
        for spec in specs
        if spec.provider in clients
    }
    if not models:
        raise RuntimeError(
            "No model API key is configured. Set at least one of: "
            + ", ".join(API_KEY_ENV_VARS)
        )
    return ModelRegistry(models)


def _load_dotenv_from_cwd() -> None:
    """Load .env from the working directory upward; .env beats stale environment variables."""
    from dotenv import find_dotenv, load_dotenv

    if env_path := find_dotenv(usecwd=True):
        load_dotenv(env_path, override=True)


def _is_configured(client: Any) -> bool:
    """False for no client or an empty api_key; True for clients without an api_key."""
    if client is None:
        return False
    key = getattr(client, "api_key", "unset")
    return key == "unset" or bool(key)