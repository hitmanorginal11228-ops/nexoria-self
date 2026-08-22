"""
Clock Module — keeps a live clock in the account's profile last name or
"about" bio, on a configurable interval and timezone.

Config schema (stored in PluginState.config):
{
    "target": "last_name" | "bio",     # where to show the clock
    "timezone": "Asia/Tehran",          # IANA tz name
    "update_interval_seconds": 60,
    "format": "%H:%M",
    "base_last_name": "",               # preserved text the clock is appended to (target=last_name)
    "base_bio": ""                      # preserved text the clock is appended to (target=bio)
}
"""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from telethon.tl.functions.account import UpdateProfileRequest

from app.core.logging import get_logger
from app.modules.base import BaseModule, register_module

logger = get_logger(__name__)


@register_module
class ClockModule(BaseModule):
    slug = "clock_module"
    name = "Profile Clock"
    description = "نمایش ساعت زنده روی نام یا بیوگرافی پروفایل"
    default_diamond_cost = 5

    async def on_enable(self) -> None:
        await self.run_once()

    async def on_disable(self) -> None:
        target = self.config.get("target", "last_name")
        if target == "last_name":
            await self.client(UpdateProfileRequest(last_name=self.config.get("base_last_name", "")))
        else:
            await self.client(UpdateProfileRequest(about=self.config.get("base_bio", "")))

    async def run_once(self) -> None:
        tz_name = self.config.get("timezone", "UTC")
        fmt = self.config.get("format", "%H:%M")
        target = self.config.get("target", "last_name")

        try:
            now = datetime.now(ZoneInfo(tz_name))
        except Exception:
            logger.warning("Invalid timezone '%s' for account %s — falling back to UTC", tz_name, self.account_id)
            now = datetime.now(ZoneInfo("UTC"))

        clock_text = now.strftime(fmt)

        if target == "last_name":
            base = self.config.get("base_last_name", "")
            new_value = f"{base} {clock_text}".strip()
            await self.client(UpdateProfileRequest(last_name=new_value))
        else:
            base = self.config.get("base_bio", "")
            new_value = f"{base} {clock_text}".strip()[:70]  # Telegram bio limit
            await self.client(UpdateProfileRequest(about=new_value))

        logger.debug("Clock updated for account %s -> %s", self.account_id, clock_text)
