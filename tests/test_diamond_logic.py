"""
Pure-logic test for the insufficient-balance guard in crud.adjust_diamonds.
Uses a lightweight stand-in instead of a real DB session/engine.
"""
import pytest

from app.database.models import Wallet
from app.utils.exceptions import InsufficientDiamondsError


class _FakeAsyncSession:
    def __init__(self):
        self.added = []

    def add(self, obj):
        self.added.append(obj)

    async def flush(self):
        return None


@pytest.mark.asyncio
async def test_adjust_diamonds_raises_when_insufficient():
    from app.database.crud import adjust_diamonds

    wallet = Wallet(id="w1", user_id="u1", diamond_balance=5)
    db = _FakeAsyncSession()

    with pytest.raises(InsufficientDiamondsError):
        await adjust_diamonds(db, wallet, -10, reason="test")

    assert wallet.diamond_balance == 5  # unchanged


@pytest.mark.asyncio
async def test_adjust_diamonds_credits_and_debits():
    from app.database.crud import adjust_diamonds

    wallet = Wallet(id="w1", user_id="u1", diamond_balance=5)
    db = _FakeAsyncSession()

    await adjust_diamonds(db, wallet, 10, reason="topup")
    assert wallet.diamond_balance == 15

    await adjust_diamonds(db, wallet, -5, reason="spend")
    assert wallet.diamond_balance == 10
    assert len(db.added) == 2
