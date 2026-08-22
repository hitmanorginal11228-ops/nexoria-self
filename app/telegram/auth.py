"""
Interactive login flow for connecting a real Telegram account by phone
number, following Telethon's standard send-code / sign-in / 2FA sequence.

This is a stateful, multi-step flow (the user needs to receive an SMS/Telegram
code out-of-band), so `LoginSession` objects are kept in a short-lived
in-memory registry keyed by a login_id the dashboard/API hands back to the
client between steps.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from telethon import TelegramClient
from telethon.errors import (
    PhoneCodeInvalidError,
    SessionPasswordNeededError,
)
from telethon.sessions import StringSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.database.base import session_scope
from app.database.models import TelegramAccount, TelegramSession
from app.security.encryption import SessionCipher
from app.utils.exceptions import AuthenticationError

logger = get_logger(__name__)


@dataclass
class _PendingLogin:
    client: TelegramClient
    phone_number: str
    phone_code_hash: str
    owner_id: str


class TelegramAuthService:
    """Orchestrates the phone -> code -> (optional 2FA) -> stored session flow."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._cipher = SessionCipher()
        self._pending: dict[str, _PendingLogin] = {}

    async def request_code(self, owner_id: str, phone_number: str) -> str:
        """Step 1: send the login code to the user's Telegram/SMS. Returns a login_id."""
        client = TelegramClient(
            StringSession(),
            self._settings.telegram_api_id,
            self._settings.telegram_api_hash,
            device_model=self._settings.telegram_device_model,
        )
        await client.connect()
        sent = await client.send_code_request(phone_number)

        login_id = str(uuid.uuid4())
        self._pending[login_id] = _PendingLogin(
            client=client,
            phone_number=phone_number,
            phone_code_hash=sent.phone_code_hash,
            owner_id=owner_id,
        )
        logger.info("Login code requested for %s", phone_number)
        return login_id

    async def submit_code(self, login_id: str, code: str, password: str | None = None) -> TelegramAccount:
        """Step 2 (+ optional step 3 for 2FA): verify the code and persist the session."""
        pending = self._pending.get(login_id)
        if pending is None:
            raise AuthenticationError("Login session expired or not found — request a new code")

        client = pending.client
        try:
            try:
                await client.sign_in(
                    phone=pending.phone_number,
                    code=code,
                    phone_code_hash=pending.phone_code_hash,
                )
            except SessionPasswordNeededError:
                if not password:
                    raise AuthenticationError("Two-factor password required") from None
                await client.sign_in(password=password)
            except PhoneCodeInvalidError as exc:
                raise AuthenticationError("Invalid login code") from exc

            me = await client.get_me()
            session_string = client.session.save()

        finally:
            await client.disconnect()
            self._pending.pop(login_id, None)

        async with session_scope() as db:
            account = TelegramAccount(
                owner_id=pending.owner_id,
                phone_number=pending.phone_number,
                telegram_user_id=me.id,
                display_name=(me.first_name or "") + (f" {me.last_name}" if me.last_name else ""),
                is_connected=True,
            )
            db.add(account)
            await db.flush()

            db.add(TelegramSession(
                account_id=account.id,
                encrypted_session=self._cipher.encrypt(session_string),
                is_active=True,
            ))

        logger.info("Telegram account %s connected for owner %s", account.id, pending.owner_id)
        return account


telegram_auth_service = TelegramAuthService()
