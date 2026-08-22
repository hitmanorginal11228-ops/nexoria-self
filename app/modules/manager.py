"""
Ties the plugin registry, the database (PluginState/Plugin rows), diamond
billing, and live Telethon clients together: enabling a module for an
account means (1) checking/charging diamonds, (2) instantiating the module
class against that account's connected client, and (3) calling on_enable().
"""
from __future__ import annotations

from sqlalchemy import select

from app.core.logging import get_logger
from app.database import crud
from app.database.base import session_scope
from app.database.models import Plugin, PluginState
from app.modules.base import PLUGIN_REGISTRY, BaseModule
from app.telegram.client_manager import client_manager
from app.utils.exceptions import PluginError

logger = get_logger(__name__)


class ModuleManager:
    def __init__(self) -> None:
        # (account_id, slug) -> live module instance
        self._active: dict[tuple[str, str], BaseModule] = {}

    async def enable(self, account_id: str, owner_user_id: str, slug: str, config: dict | None = None) -> BaseModule:
        module_cls = PLUGIN_REGISTRY.get(slug)
        if module_cls is None:
            raise PluginError(f"Unknown plugin '{slug}'")

        async with session_scope() as db:
            plugin_row = (await db.execute(select(Plugin).where(Plugin.slug == slug))).scalar_one_or_none()
            cost = plugin_row.diamond_cost if plugin_row else module_cls.default_diamond_cost

            if cost > 0:
                wallet = await crud.get_or_create_wallet(db, owner_user_id)
                await crud.adjust_diamonds(
                    db, wallet, -cost, reason=f"enable:{slug}",
                    reference_type="plugin", reference_id=slug,
                )

            state = await crud.get_plugin_state(db, account_id, slug)
            merged_config = {**(state.config if state else {}), **(config or {})}
            if state is None:
                state = PluginState(account_id=account_id, plugin_slug=slug, is_enabled=True, config=merged_config)
                db.add(state)
            else:
                state.is_enabled = True
                state.config = merged_config

        client = await client_manager.get_client(account_id)
        instance = module_cls(client=client, account_id=account_id, config=merged_config)
        await instance.on_enable()
        self._active[(account_id, slug)] = instance
        logger.info("Plugin '%s' enabled for account %s", slug, account_id)
        return instance

    async def disable(self, account_id: str, slug: str) -> None:
        instance = self._active.pop((account_id, slug), None)
        if instance is not None:
            await instance.on_disable()

        async with session_scope() as db:
            state = await crud.get_plugin_state(db, account_id, slug)
            if state is not None:
                state.is_enabled = False

        logger.info("Plugin '%s' disabled for account %s", slug, account_id)

    def get_active(self, account_id: str, slug: str) -> BaseModule | None:
        return self._active.get((account_id, slug))

    async def restore_enabled_modules(self, account_id: str) -> None:
        """Call after (re)connecting a client to re-enable whatever was persisted as enabled."""
        async with session_scope() as db:
            result = await db.execute(
                select(PluginState).where(PluginState.account_id == account_id, PluginState.is_enabled.is_(True))
            )
            states = list(result.scalars().all())

        for state in states:
            module_cls = PLUGIN_REGISTRY.get(state.plugin_slug)
            if module_cls is None:
                continue
            client = await client_manager.get_client(account_id)
            instance = module_cls(client=client, account_id=account_id, config=state.config)
            await instance.on_enable()
            self._active[(account_id, state.plugin_slug)] = instance


module_manager = ModuleManager()
