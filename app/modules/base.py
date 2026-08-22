"""
Plugin architecture.

Every feature module (clock, auto-reply, ...) subclasses `BaseModule` and
registers itself with `PLUGIN_REGISTRY`. The scheduler and the Telegram
event dispatcher both use this registry to discover what's available and
what's enabled per-account, so adding a new capability never requires
touching core code — just add a new module file and import it once in
`app/modules/__init__.py`.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar

from telethon import TelegramClient

from app.core.logging import get_logger

logger = get_logger(__name__)


class BaseModule(ABC):
    """Base class every plugin module must implement."""

    slug: ClassVar[str]
    name: ClassVar[str]
    description: ClassVar[str] = ""
    default_diamond_cost: ClassVar[int] = 0

    def __init__(self, client: TelegramClient, account_id: str, config: dict[str, Any]):
        self.client = client
        self.account_id = account_id
        self.config = config

    @abstractmethod
    async def on_enable(self) -> None:
        """Called once when the module is turned on for an account."""

    @abstractmethod
    async def on_disable(self) -> None:
        """Called once when the module is turned off — must clean up (timers, profile state, etc.)."""

    async def run_once(self) -> None:
        """Optional single-shot tick, invoked by the scheduler for interval/cron-based modules."""
        return None

    async def handle_event(self, event: Any) -> None:
        """Optional Telegram event hook (new message, etc.) for reactive modules."""
        return None


class PluginRegistry:
    def __init__(self) -> None:
        self._modules: dict[str, type[BaseModule]] = {}

    def register(self, module_cls: type[BaseModule]) -> type[BaseModule]:
        if not getattr(module_cls, "slug", None):
            raise ValueError(f"{module_cls.__name__} must define a `slug`")
        self._modules[module_cls.slug] = module_cls
        logger.debug("Registered plugin module: %s", module_cls.slug)
        return module_cls

    def get(self, slug: str) -> type[BaseModule] | None:
        return self._modules.get(slug)

    def all(self) -> dict[str, type[BaseModule]]:
        return dict(self._modules)


PLUGIN_REGISTRY = PluginRegistry()


def register_module(module_cls: type[BaseModule]) -> type[BaseModule]:
    """Class decorator: `@register_module` on a BaseModule subclass."""
    return PLUGIN_REGISTRY.register(module_cls)
