"""
Auto Reply Module — replies to incoming private messages based on
configurable keyword rules, with blacklist/whitelist support.

Config schema:
{
    "rules": [{"match": "قیمت", "reply": "لیست قیمت‌ها به زودی ارسال می‌شود"}],
    "default_reply": "در حال حاضر پاسخگو نیستم، به زودی پاسخ می‌دهم.",
    "whitelist_user_ids": [],   # if non-empty, ONLY these senders get auto-replies
    "blacklist_user_ids": [],   # these senders never get auto-replies
    "cooldown_seconds": 300     # don't reply to the same sender more than once per cooldown
}
"""
from __future__ import annotations

import time

from telethon import events

from app.core.logging import get_logger
from app.modules.base import BaseModule, register_module

logger = get_logger(__name__)


@register_module
class AutoReplyModule(BaseModule):
    slug = "auto_reply_module"
    name = "Auto Reply"
    description = "پاسخ خودکار به پیام‌های خصوصی بر اساس قوانین قابل تنظیم"
    default_diamond_cost = 10

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._last_reply_at: dict[int, float] = {}
        self._handler = None

    async def on_enable(self) -> None:
        async def handler(event: events.NewMessage.Event) -> None:
            await self.handle_event(event)

        self._handler = handler
        self.client.add_event_handler(handler, events.NewMessage(incoming=True, func=lambda e: e.is_private))
        logger.info("Auto-reply enabled for account %s", self.account_id)

    async def on_disable(self) -> None:
        if self._handler is not None:
            self.client.remove_event_handler(self._handler, events.NewMessage)
            self._handler = None
        logger.info("Auto-reply disabled for account %s", self.account_id)

    async def handle_event(self, event: events.NewMessage.Event) -> None:
        sender_id = event.sender_id
        whitelist = set(self.config.get("whitelist_user_ids", []))
        blacklist = set(self.config.get("blacklist_user_ids", []))

        if sender_id in blacklist:
            return
        if whitelist and sender_id not in whitelist:
            return

        cooldown = self.config.get("cooldown_seconds", 300)
        last = self._last_reply_at.get(sender_id, 0.0)
        if time.time() - last < cooldown:
            return

        text = (event.raw_text or "").strip()
        reply_text = None
        for rule in self.config.get("rules", []):
            if rule.get("match", "").lower() in text.lower():
                reply_text = rule.get("reply")
                break

        if reply_text is None:
            reply_text = self.config.get("default_reply")

        if reply_text:
            await event.reply(reply_text)
            self._last_reply_at[sender_id] = time.time()
            logger.debug("Auto-replied to %s for account %s", sender_id, self.account_id)
