"""
One-time setup: creates DB tables (dev only — use Alembic for production),
seeds the Plugin registry rows from PLUGIN_REGISTRY, and creates the first
owner user.

Usage:
    python -m scripts.bootstrap --email you@example.com --password "..."
"""
from __future__ import annotations

import argparse
import asyncio

from sqlalchemy import select

import app.modules  # noqa: F401 — registers built-in plugin modules
from app.database.base import init_models, session_scope
from app.database.models import Plugin, User
from app.modules.base import PLUGIN_REGISTRY
from app.security.auth import hash_password


async def seed_plugins() -> None:
    async with session_scope() as db:
        for slug, module_cls in PLUGIN_REGISTRY.all().items():
            existing = (await db.execute(select(Plugin).where(Plugin.slug == slug))).scalar_one_or_none()
            if existing:
                continue
            db.add(Plugin(
                slug=slug,
                name=module_cls.name,
                description=module_cls.description,
                diamond_cost=module_cls.default_diamond_cost,
                is_available=True,
            ))
    print(f"Seeded {len(PLUGIN_REGISTRY.all())} plugin(s).")


async def create_owner(email: str, password: str) -> None:
    async with session_scope() as db:
        existing = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if existing:
            print(f"User {email} already exists — skipping.")
            return
        db.add(User(email=email, password_hash=hash_password(password), role="owner"))
    print(f"Created owner user {email}.")


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()

    await init_models()
    await seed_plugins()
    await create_owner(args.email, args.password)


if __name__ == "__main__":
    asyncio.run(main())
