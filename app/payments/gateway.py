"""
Gateway Interface — every real payment provider (Stripe, Zarinpal, manual
bank transfer, etc.) implements this so PaymentService never depends on a
specific provider's SDK directly.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class PaymentIntentResult:
    provider_reference: str
    checkout_url: str | None
    status: str  # "pending" | "verified" | "failed"


@dataclass
class VerificationResult:
    verified: bool
    provider_reference: str
    raw_payload: dict


class PaymentGateway(ABC):
    """Implement this for each real payment provider."""

    name: str

    @abstractmethod
    async def create_intent(self, *, amount: float, currency: str, metadata: dict) -> PaymentIntentResult:
        """Start a payment — e.g. create a Stripe Checkout Session — and return where to send the user."""

    @abstractmethod
    async def verify(self, *, provider_reference: str, payload: dict) -> VerificationResult:
        """Verify a callback/webhook payload actually corresponds to a completed payment."""


class ManualGateway(PaymentGateway):
    """
    Reference implementation for manual/offline payments (e.g. bank transfer
    verified by an operator in the dashboard). Real providers (Stripe,
    Zarinpal, etc.) should be added as separate classes implementing the
    same interface — wire signature verification into `verify()`.
    """

    name = "manual"

    async def create_intent(self, *, amount: float, currency: str, metadata: dict) -> PaymentIntentResult:
        import uuid

        return PaymentIntentResult(
            provider_reference=str(uuid.uuid4()),
            checkout_url=None,
            status="pending",
        )

    async def verify(self, *, provider_reference: str, payload: dict) -> VerificationResult:
        # Manual payments are verified explicitly by an operator via the dashboard,
        # not via an automatic callback — see PaymentService.mark_verified_by_operator.
        return VerificationResult(verified=False, provider_reference=provider_reference, raw_payload=payload)
