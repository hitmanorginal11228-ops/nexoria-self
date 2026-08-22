from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, get_db
from app.api.schemas import PurchaseRequest, PurchaseResponse, WalletResponse
from app.database import crud
from app.database.models import User
from app.payments.gateway import ManualGateway
from app.payments.service import PaymentService

router = APIRouter(prefix="/api/diamonds", tags=["diamonds"])

# Swap ManualGateway for a real provider (Stripe, Zarinpal, ...) implementing PaymentGateway.
_payment_service = PaymentService(gateway=ManualGateway())


@router.get("/wallet", response_model=WalletResponse)
async def get_wallet(user: User = Depends(get_current_user), db=Depends(get_db)) -> WalletResponse:
    wallet = await crud.get_or_create_wallet(db, user.id)
    return WalletResponse(diamond_balance=wallet.diamond_balance)


@router.post("/purchase", response_model=PurchaseResponse)
async def purchase(payload: PurchaseRequest, user: User = Depends(get_current_user)) -> PurchaseResponse:
    payment = await _payment_service.start_purchase(user.id, payload.amount, payload.currency)
    return PurchaseResponse(
        payment_id=payment.id,
        checkout_url=None,
        diamonds_purchased=payment.diamonds_purchased,
        status=payment.status,
    )


@router.post("/purchase/{payment_id}/confirm", response_model=PurchaseResponse)
async def confirm_purchase(payment_id: str, user: User = Depends(get_current_user)) -> PurchaseResponse:
    """Operator-confirmed (manual gateway) verification — swap for a webhook route with a real provider."""
    payment = await _payment_service.mark_verified_by_operator(payment_id)
    return PurchaseResponse(
        payment_id=payment.id,
        checkout_url=None,
        diamonds_purchased=payment.diamonds_purchased,
        status=payment.status,
    )
