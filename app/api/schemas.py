from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RequestCodeRequest(BaseModel):
    phone_number: str = Field(examples=["+989121234567"])


class RequestCodeResponse(BaseModel):
    login_id: str


class SubmitCodeRequest(BaseModel):
    login_id: str
    code: str
    password: str | None = None


class AccountResponse(BaseModel):
    id: str
    phone_number: str
    display_name: str | None
    is_connected: bool
    timezone: str

    model_config = {"from_attributes": True}


class PluginResponse(BaseModel):
    slug: str
    name: str
    description: str | None
    diamond_cost: int
    is_available: bool

    model_config = {"from_attributes": True}


class EnablePluginRequest(BaseModel):
    slug: str
    config: dict = Field(default_factory=dict)


class WalletResponse(BaseModel):
    diamond_balance: int


class PurchaseRequest(BaseModel):
    amount: float
    currency: str | None = None


class PurchaseResponse(BaseModel):
    payment_id: str
    checkout_url: str | None
    diamonds_purchased: int
    status: str


class LogEntryResponse(BaseModel):
    level: str
    source: str
    message: str
    created_at: str
