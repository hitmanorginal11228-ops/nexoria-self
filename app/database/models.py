"""
ORM models.

Tables: users, telegram_accounts, sessions, wallets, diamond_transactions,
payments, scheduled_tasks, plugins, audit_logs, settings.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class User(TimestampMixin, Base):
    """A dashboard operator/owner account — distinct from the Telegram account being automated."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(32), default="operator")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    accounts: Mapped[list["TelegramAccount"]] = relationship(back_populates="owner")
    wallet: Mapped["Wallet"] = relationship(back_populates="user", uselist=False)


class TelegramAccount(TimestampMixin, Base):
    """A real Telegram account (phone number) connected to the userbot."""

    __tablename__ = "telegram_accounts"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    phone_number: Mapped[str] = mapped_column(String(32), index=True)
    telegram_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_connected: Mapped[bool] = mapped_column(Boolean, default=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")

    owner: Mapped[User] = relationship(back_populates="accounts")
    session: Mapped["TelegramSession"] = relationship(back_populates="account", uselist=False)
    plugin_states: Mapped[list["PluginState"]] = relationship(back_populates="account")


class TelegramSession(TimestampMixin, Base):
    """Encrypted MTProto session string for a single TelegramAccount."""

    __tablename__ = "telegram_sessions"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    account_id: Mapped[str] = mapped_column(ForeignKey("telegram_accounts.id"), unique=True)
    encrypted_session: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    account: Mapped[TelegramAccount] = relationship(back_populates="session")


class Wallet(TimestampMixin, Base):
    """Diamond credit balance for a dashboard User."""

    __tablename__ = "wallets"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True)
    diamond_balance: Mapped[int] = mapped_column(Integer, default=0)

    user: Mapped[User] = relationship(back_populates="wallet")
    diamond_transactions: Mapped[list["DiamondTransaction"]] = relationship(back_populates="wallet")


class DiamondTransaction(TimestampMixin, Base):
    """Every diamond credit/debit — purchases, module activation costs, refunds."""

    __tablename__ = "diamond_transactions"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    wallet_id: Mapped[str] = mapped_column(ForeignKey("wallets.id"))
    amount: Mapped[int] = mapped_column(Integer)  # positive = credit, negative = debit
    reason: Mapped[str] = mapped_column(String(255))
    reference_type: Mapped[str | None] = mapped_column(String(64), nullable=True)  # e.g. "payment", "plugin"
    reference_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    wallet: Mapped[Wallet] = relationship(back_populates="diamond_transactions")


class Payment(TimestampMixin, Base):
    """A real-money payment intent/record from an external gateway."""

    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    provider: Mapped[str] = mapped_column(String(64))  # e.g. "stripe", "manual"
    provider_reference: Mapped[str] = mapped_column(String(255), index=True)
    amount: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    diamonds_purchased: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending|verified|failed|refunded
    raw_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class Plugin(TimestampMixin, Base):
    """Registry of available plugin modules (not per-account state — see PluginState)."""

    __tablename__ = "plugins"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # e.g. "clock_module"
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    diamond_cost: Mapped[int] = mapped_column(Integer, default=0)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)


class PluginState(TimestampMixin, Base):
    """Per-account enabled/disabled state and config for a plugin."""

    __tablename__ = "plugin_states"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    account_id: Mapped[str] = mapped_column(ForeignKey("telegram_accounts.id"))
    plugin_slug: Mapped[str] = mapped_column(ForeignKey("plugins.slug"))
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    config: Mapped[dict] = mapped_column(JSON, default=dict)

    account: Mapped[TelegramAccount] = relationship(back_populates="plugin_states")


class ScheduledTask(TimestampMixin, Base):
    """A scheduler job — either interval-based (seconds) or cron-based."""

    __tablename__ = "scheduled_tasks"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    account_id: Mapped[str] = mapped_column(ForeignKey("telegram_accounts.id"))
    plugin_slug: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(255))
    trigger_type: Mapped[str] = mapped_column(String(16))  # "interval" | "cron"
    trigger_value: Mapped[str] = mapped_column(String(128))  # e.g. "60" seconds, or "*/5 * * * *"
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(TimestampMixin, Base):
    """Security-relevant audit trail — logins, session changes, permission changes, payments."""

    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    actor_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(128))
    target_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class AppLog(TimestampMixin, Base):
    """General application/runtime log entries surfaced in the dashboard's Logs view."""

    __tablename__ = "app_logs"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    level: Mapped[str] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(128))
    message: Mapped[str] = mapped_column(Text)
    account_id: Mapped[str | None] = mapped_column(ForeignKey("telegram_accounts.id"), nullable=True)


class SettingRecord(TimestampMixin, Base):
    """Simple key/value settings store for runtime-configurable options."""

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)
