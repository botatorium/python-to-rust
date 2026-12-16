# ============================================================================
# runtime.py — startup: gather everything the app needs, once
# Depends on: models, toolchain.
# ============================================================================

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from .models import DEFAULT_SPECS, ModelRegistry, ModelSpec, load_model_registry
from .toolchain import Toolchain, resolve_toolchain


@dataclass(frozen=True)
class Runtime:
    """Everything fixed at startup. Built once by build_runtime()."""

    toolchain: Toolchain
    system_info: Any
    models: ModelRegistry

    @property
    def model_ids(self) -> list[str]:
        return self.models.ids


def build_runtime(
    *,
    client_factories: Mapping[str, Callable[[], Any]] | None = None,
    system_info_fn: Callable[[], Any] | None = None,
    rust_info_fn: Callable[[], Mapping[str, Any] | None] | None = None,
    specs: tuple[ModelSpec, ...] = DEFAULT_SPECS,
    platform: str | None = None,
    load_env: bool = True,
) -> Runtime:
    """Register configured models, resolve rustc and gather system info. Call once.

    The keyword arguments let tests replace each outside dependency.
    """
    models = load_model_registry(
        client_factories=client_factories, specs=specs, load_env=load_env
    )
    if system_info_fn is None or rust_info_fn is None:
        from .system_info import retrieve_system_info, rust_toolchain_info

        system_info_fn = system_info_fn or retrieve_system_info
        rust_info_fn = rust_info_fn or rust_toolchain_info

    return Runtime(
        toolchain=resolve_toolchain(rust_info_fn(), platform=platform),
        system_info=system_info_fn(),
        models=models,
    )
