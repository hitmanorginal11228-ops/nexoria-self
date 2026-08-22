"""Thin CRUD helpers. Kept free of business logic — that belongs in service classes."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import (
    AppLog,
    DiamondTransaction,
    Plugin,
    PluginState,
    TelegramAccount,
    TelegramSession,
    User,
    Wallet,
)
from app.utils.exceptions import InsufficientDiamondsError, SessionNotFoundError


# --- Users & wallets -------------------------------------------------------

async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def get_or_create_wallet(db: AsyncSession, user_id: str) -> Wallet:
    result = await db.execute(select(Wallet).where(Wallet.user_id == user_id))
    wallet = result.scalar_one_or_none()
    if wallet is None:
        wallet = Wallet(user_id=user_id, diamond_balance=0)
        db.add(wallet)
        await db.flush()
    return wallet


async def adjust_diamonds(
    db: AsyncSession, wallet: Wallet, amount: int, reason: str,
    reference_type: str | None = None, reference_id: str | None = None,
) -> Wallet:
    if amount < 0 and wallet.diamond_balance + amount < 0:
        raise InsufficientDiamondsError(
            f"Wallet {wallet.id} has {wallet.diamond_balance}, needs {-amount}"
        )
    wallet.diamond_balance += amount
    db.add(DiamondTransaction(
        wallet_id=wallet.id, amount=amount, reason=reason,
        reference_type=reference_type, reference_id=reference_id,
    ))
    await db.flush()
    return wallet


# --- Telegram accounts & sessions ------------------------------------------

async def get_account(db: AsyncSession, account_id: str) -> TelegramAccount | None:
    result = await db.execute(select(TelegramAccount).where(TelegramAccount.id == account_id))
    return result.scalar_one_or_none()


async def get_session_for_account(db: AsyncSession, account_id: str) -> TelegramSession:
    result = await db.execute(
        select(TelegramSession).where(TelegramSession.account_id == account_id)
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise SessionNotFoundError(f"No session stored for account {account_id}")
    return session


# --- Plugins -----------------------------------------------------------------

async def get_plugin_state(db: AsyncSession, account_id: str, plugin_slug: str) -> PluginState | None:
    result = await db.execute(
        select(PluginState).where(
            PluginState.account_id == account_id, PluginState.plugin_slug == plugin_slug
        )
    )
    return result.scalar_one_or_none()


async def list_plugins(db: AsyncSession) -> list[Plugin]:
    result = await db.execute(select(Plugin).where(Plugin.is_available.is_(True)))
    return list(result.scalars().all())


# --- Logs ---------------------------------------------------------------------

async def write_log(db: AsyncSession, *, level: str, source: str, message: str, account_id: str | None = None) -> None:
    db.add(AppLog(level=level, source=source, message=message, account_id=account_id))
    await db.flush()
