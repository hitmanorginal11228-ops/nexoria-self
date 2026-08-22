"""
Manages live Telethon `TelegramClient` instances for every connected
TelegramAccount — one client per account, kept in an in-memory registry
for the lifetime of the process.

Session strings are only ever decrypted in memory and handed to Telethon's
StringSession; they are never written to disk unencrypted.
"""
from __future__ import annotations

import asyncio

from telethon import TelegramClient
from telethon.sessions import StringSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.database.base import session_scope
from app.database import crud
from app.security.encryption import SessionCipher
from app.utils.exceptions import SessionNotFoundError

logger = get_logger(__name__)


class ClientManager:
    """Process-wide singleton registry of active Telethon clients, keyed by account_id."""

    def __init__(self) -> None:
        self._clients: dict[str, TelegramClient] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._cipher = SessionCipher()
        self._settings = get_settings()

    def _lock_for(self, account_id: str) -> asyncio.Lock:
        return self._locks.setdefault(account_id, asyncio.Lock())

    async def get_client(self, account_id: str) -> TelegramClient:
        """Return an already-connected client, or connect it from its stored session."""
        if account_id in self._clients and self._clients[account_id].is_connected():
            return self._clients[account_id]

        async with self._lock_for(account_id):
            if account_id in self._clients and self._clients[account_id].is_connected():
                return self._clients[account_id]

            async with session_scope() as db:
                session_row = await crud.get_session_for_account(db, account_id)
                session_string = self._cipher.decrypt(session_row.encrypted_session)

            client = TelegramClient(
                StringSession(session_string),
                self._settings.telegram_api_id,
                self._settings.telegram_api_hash,
                device_model=self._settings.telegram_device_model,
                flood_sleep_threshold=self._settings.telegram_flood_sleep_threshold,
            )
            await client.connect()
            if not await client.is_user_authorized():
                await client.disconnect()
                raise SessionNotFoundError(f"Stored session for account {account_id} is no longer authorized")

            self._clients[account_id] = client
            logger.info("Connected Telegram client for account %s", account_id, extra={"extra_fields": {"account_id": account_id}})
            return client

    async def disconnect(self, account_id: str) -> None:
        client = self._clients.pop(account_id, None)
        if client is not None:
            await client.disconnect()
            logger.info("Disconnected Telegram client for account %s", account_id)

    async def disconnect_all(self) -> None:
        for account_id in list(self._clients.keys()):
            await self.disconnect(account_id)

    def is_connected(self, account_id: str) -> bool:
        client = self._clients.get(account_id)
        return bool(client and client.is_connected())


# Process-wide singleton — import this rather than instantiating ClientManager yourself.
client_manager = ClientManager()
