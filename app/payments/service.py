"""
Payment Service — orchestrates creating a payment intent, verifying it, and
crediting the user's diamond wallet exactly once per verified payment.
"""
from __future__ import annotations

import math

from sqlalchemy import select

from app.core.config import get_settings
from app.core.logging import get_logger
from app.database import crud
from app.database.base import session_scope
from app.database.models import Payment
from app.payments.gateway import PaymentGateway
from app.utils.exceptions import PaymentVerificationError

logger = get_logger(__name__)


class PaymentService:
    def __init__(self, gateway: PaymentGateway):
        self._gateway = gateway
        self._settings = get_settings()

    def diamonds_for_amount(self, amount: float) -> int:
        return math.floor(amount / self._settings.diamond_unit_price)

    async def start_purchase(self, user_id: str, amount: float, currency: str | None = None) -> Payment:
        currency = currency or self._settings.payment_currency
        diamonds = self.diamonds_for_amount(amount)
        intent = await self._gateway.create_intent(
            amount=amount, currency=currency, metadata={"user_id": user_id},
        )

        async with session_scope() as db:
            payment = Payment(
                user_id=user_id,
                provider=self._gateway.name,
                provider_reference=intent.provider_reference,
                amount=amount,
                currency=currency,
                diamonds_purchased=diamonds,
                status=intent.status,
            )
            db.add(payment)
            await db.flush()
            await db.refresh(payment)

        logger.info("Payment intent %s created for user %s (%s %s)", payment.id, user_id, amount, currency)
        return payment

    async def handle_callback(self, provider_reference: str, payload: dict) -> Payment:
        """Call this from the webhook route. Idempotent — a payment is only ever credited once."""
        result = await self._gateway.verify(provider_reference=provider_reference, payload=payload)
        if not result.verified:
            raise PaymentVerificationError(f"Verification failed for {provider_reference}")

        return await self._finalize(provider_reference, payload)

    async def mark_verified_by_operator(self, payment_id: str) -> Payment:
        """For manual/offline gateways: an operator confirms the payment in the dashboard."""
        async with session_scope() as db:
            result = await db.execute(select(Payment).where(Payment.id == payment_id))
            payment = result.scalar_one_or_none()
            if payment is None:
                raise PaymentVerificationError(f"Payment {payment_id} not found")
            return await self._finalize(payment.provider_reference, payment.raw_payload or {})

    async def _finalize(self, provider_reference: str, payload: dict) -> Payment:
        async with session_scope() as db:
            result = await db.execute(select(Payment).where(Payment.provider_reference == provider_reference))
            payment = result.scalar_one_or_none()
            if payment is None:
                raise PaymentVerificationError(f"No payment record for reference {provider_reference}")

            if payment.status == "verified":
                return payment  # already credited — idempotent

            payment.status = "verified"
            payment.raw_payload = payload

            wallet = await crud.get_or_create_wallet(db, payment.user_id)
            await crud.adjust_diamonds(
                db, wallet, payment.diamonds_purchased,
                reason="payment_verified", reference_type="payment", reference_id=payment.id,
            )
            await db.flush()
            await db.refresh(payment)

        logger.info("Payment %s verified and credited (%s diamonds)", payment.id, payment.diamonds_purchased)
        return payment
