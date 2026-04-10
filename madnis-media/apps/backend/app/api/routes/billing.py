from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.deps import CurrentUserId
from app.models import PaymentMethodType, SubscriptionTier
from app.services.billing_service import (
    BillingService,
    get_billing_service,
    serialize_api_access,
    serialize_invoice_page,
    serialize_invoice_record,
    serialize_payment_method_record,
    serialize_plan_record,
    serialize_subscription_record,
    serialize_usage_stats,
)

router = APIRouter(prefix="/billing", tags=["billing"])
logger = logging.getLogger(__name__)


# ============================================================================
# REQUEST/RESPONSE SCHEMAS
# ============================================================================


class PlanResponse(BaseModel):
    id: str
    name: str
    tier: str
    description: str | None
    price_monthly: int
    price_yearly: int
    currency: str
    features: list[str]
    limits: dict[str, Any]


class SubscriptionResponse(BaseModel):
    id: str
    user_id: str
    plan_id: str
    plan: PlanResponse | None
    status: str
    current_period_start: str | None
    current_period_end: str | None
    cancel_at_period_end: bool
    canceled_at: str | None
    trial_start: str | None
    trial_end: str | None
    created_at: str
    updated_at: str


class CreateSubscriptionRequest(BaseModel):
    plan_id: str
    payment_method_id: str | None = None
    billing_interval: str = "monthly"


class UpdateSubscriptionRequest(BaseModel):
    plan_id: str | None = None
    cancel_at_period_end: bool | None = None


class PaymentMethodResponse(BaseModel):
    id: str
    user_id: str
    type: str
    brand: str | None
    last_four: str | None
    expiry_month: int | None
    expiry_year: int | None
    is_default: bool
    billing_name: str | None
    created_at: str
    updated_at: str


class CreatePaymentMethodRequest(BaseModel):
    type: PaymentMethodType = Field(default=PaymentMethodType.card)
    brand: str | None = None
    last_four: str | None = None
    expiry_month: int | None = None
    expiry_year: int | None = None
    billing_name: str | None = None
    billing_email: str | None = None
    stripe_payment_method_id: str | None = None


class InvoiceResponse(BaseModel):
    id: str
    user_id: str
    subscription_id: str | None
    amount: int
    currency: str
    status: str
    description: str | None
    invoice_number: str | None
    invoice_date: str
    period_start: str | None
    period_end: str | None
    paid_at: str | None
    pdf_url: str | None
    created_at: str


class UsageStatsResponse(BaseModel):
    projects_count: int
    storage_used_bytes: int
    storage_limit_bytes: int
    monthly_spend: int


class ApiAccessResponse(BaseModel):
    key_based_access_enabled: bool
    keys_issued: int
    requests_per_minute: int
    max_concurrent_jobs: int
    projects_count: int
    storage_used_bytes: int
    storage_limit_bytes: int


class PaginatedInvoicesResponse(BaseModel):
    items: list[InvoiceResponse]
    total: int
    page: int
    page_size: int
    pages: int


# ============================================================================
# API ENDPOINTS - PLANS
# ============================================================================


@router.get("/plans", response_model=list[PlanResponse])
async def list_plans(
    billing_service: BillingService = Depends(get_billing_service),
) -> list[PlanResponse]:
    """List all active subscription plans."""
    logger.info("Listing active subscription plans")
    plans = await billing_service.list_plans()
    logger.info("Listed active subscription plans", extra={"count": len(plans)})
    return [PlanResponse(**serialize_plan_record(plan)) for plan in plans]


@router.get("/plans/{tier}", response_model=PlanResponse)
async def get_plan_by_tier(
    tier: SubscriptionTier,
    billing_service: BillingService = Depends(get_billing_service),
) -> PlanResponse:
    """Get a specific plan by tier."""
    logger.info("Fetching plan by tier", extra={"tier": tier.value})
    plan = await billing_service.get_plan_by_tier(tier.value)
    logger.debug("Plan tier fetched", extra={"tier": tier.value})
    return PlanResponse(**serialize_plan_record(plan))


# ============================================================================
# API ENDPOINTS - SUBSCRIPTIONS
# ============================================================================


@router.get("/subscription", response_model=SubscriptionResponse | None)
async def get_current_subscription(
    user_id: CurrentUserId,
    billing_service: BillingService = Depends(get_billing_service),
) -> SubscriptionResponse | None:
    """Get the current user's active subscription."""
    logger.info("Fetching current subscription", extra={"user_id": str(user_id)})
    subscription = await billing_service.get_current_subscription(user_id)
    if not subscription:
        logger.info("No active subscription found", extra={"user_id": str(user_id)})
        return None
    logger.debug("Active subscription fetched", extra={"user_id": str(user_id)})
    return SubscriptionResponse(**serialize_subscription_record(subscription))


@router.post("/subscription", response_model=SubscriptionResponse)
async def create_subscription(
    request: CreateSubscriptionRequest,
    user_id: CurrentUserId,
    billing_service: BillingService = Depends(get_billing_service),
) -> SubscriptionResponse:
    """Create a new subscription for the current user."""
    logger.info(
        "Creating subscription",
        extra={"user_id": str(user_id), "plan_id": request.plan_id},
    )
    subscription = await billing_service.create_subscription(
        user_id,
        request.plan_id,
        payment_method_id=request.payment_method_id,
        billing_interval=request.billing_interval,
    )
    logger.info(
        "Subscription created",
        extra={"user_id": str(user_id), "subscription_id": str(subscription.get("id"))},
    )
    return SubscriptionResponse(**serialize_subscription_record(subscription))


@router.patch("/subscription", response_model=SubscriptionResponse)
async def update_subscription(
    request: UpdateSubscriptionRequest,
    user_id: CurrentUserId,
    billing_service: BillingService = Depends(get_billing_service),
) -> SubscriptionResponse:
    """Update the current user's subscription."""
    logger.info("Updating subscription", extra={"user_id": str(user_id)})
    subscription = await billing_service.update_subscription(
        user_id,
        plan_id=request.plan_id,
        cancel_at_period_end=request.cancel_at_period_end,
    )
    logger.info("Subscription updated", extra={"user_id": str(user_id)})
    return SubscriptionResponse(**serialize_subscription_record(subscription))


@router.delete("/subscription")
async def cancel_subscription_immediately(
    user_id: CurrentUserId,
    billing_service: BillingService = Depends(get_billing_service),
) -> dict[str, str]:
    """Immediately cancel the current user's subscription."""
    logger.info("Cancelling subscription immediately", extra={"user_id": str(user_id)})
    await billing_service.cancel_subscription_immediately(user_id)
    logger.info("Subscription cancelled", extra={"user_id": str(user_id)})
    return {"message": "Subscription canceled successfully"}


# ============================================================================
# API ENDPOINTS - PAYMENT METHODS
# ============================================================================


@router.get("/payment-methods", response_model=list[PaymentMethodResponse])
async def list_payment_methods(
    user_id: CurrentUserId,
    billing_service: BillingService = Depends(get_billing_service),
) -> list[PaymentMethodResponse]:
    """List all payment methods for the current user."""
    logger.info("Listing payment methods", extra={"user_id": str(user_id)})
    methods = await billing_service.list_payment_methods(user_id)
    logger.info("Listed payment methods", extra={"user_id": str(user_id), "count": len(methods)})
    return [PaymentMethodResponse(**serialize_payment_method_record(method)) for method in methods]


@router.post("/payment-methods", response_model=PaymentMethodResponse)
async def create_payment_method(
    request: CreatePaymentMethodRequest,
    user_id: CurrentUserId,
    billing_service: BillingService = Depends(get_billing_service),
) -> PaymentMethodResponse:
    """Add a new payment method for the current user."""
    logger.info(
        "Creating payment method", extra={"user_id": str(user_id), "type": request.type.value}
    )
    data = request.model_dump(exclude_unset=True)
    payment_method = await billing_service.create_payment_method(user_id, data)
    logger.info(
        "Payment method created", extra={"payment_method_id": str(payment_method.get("id"))}
    )
    return PaymentMethodResponse(**serialize_payment_method_record(payment_method))


@router.delete("/payment-methods/{payment_method_id}")
async def delete_payment_method(
    payment_method_id: str,
    user_id: CurrentUserId,
    billing_service: BillingService = Depends(get_billing_service),
) -> dict[str, str]:
    """Delete a payment method."""
    logger.info(
        "Deleting payment method",
        extra={"user_id": str(user_id), "payment_method_id": payment_method_id},
    )
    await billing_service.delete_payment_method(user_id, payment_method_id)
    logger.info("Payment method deleted", extra={"payment_method_id": payment_method_id})
    return {"message": "Payment method deleted successfully"}


@router.patch("/payment-methods/{payment_method_id}/default", response_model=PaymentMethodResponse)
async def set_default_payment_method(
    payment_method_id: str,
    user_id: CurrentUserId,
    billing_service: BillingService = Depends(get_billing_service),
) -> PaymentMethodResponse:
    """Set a payment method as the default."""
    logger.info(
        "Setting default payment method",
        extra={"user_id": str(user_id), "payment_method_id": payment_method_id},
    )
    payment_method = await billing_service.set_default_payment_method(user_id, payment_method_id)
    logger.info("Default payment method set", extra={"payment_method_id": payment_method_id})
    return PaymentMethodResponse(**serialize_payment_method_record(payment_method))


# ============================================================================
# API ENDPOINTS - INVOICES
# ============================================================================


@router.get("/invoices", response_model=PaginatedInvoicesResponse)
async def list_invoices(
    user_id: CurrentUserId,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    billing_service: BillingService = Depends(get_billing_service),
) -> PaginatedInvoicesResponse:
    """List invoices for the current user with pagination."""
    logger.info(
        "Listing invoices",
        extra={"user_id": str(user_id), "page": page, "page_size": page_size},
    )
    invoice_page = await billing_service.list_invoices(
        user_id,
        page=page,
        page_size=page_size,
    )

    logger.info(
        "Listed invoices",
        extra={
            "user_id": str(user_id),
            "count": len(invoice_page["items"]),
            "total": invoice_page["total"],
        },
    )
    return PaginatedInvoicesResponse(**serialize_invoice_page(invoice_page))


@router.get("/invoices/recent", response_model=list[InvoiceResponse])
async def get_recent_invoices(
    user_id: CurrentUserId,
    limit: int = Query(10, ge=1, le=50),
    billing_service: BillingService = Depends(get_billing_service),
) -> list[InvoiceResponse]:
    """Get recent invoices for the current user."""
    logger.info("Fetching recent invoices", extra={"user_id": str(user_id), "limit": limit})
    invoices = await billing_service.get_recent_invoices(user_id, limit=limit)
    logger.debug("Fetched recent invoices", extra={"user_id": str(user_id), "count": len(invoices)})
    return [InvoiceResponse(**serialize_invoice_record(invoice)) for invoice in invoices]


# ============================================================================
# API ENDPOINTS - USAGE STATS
# ============================================================================


@router.get("/usage", response_model=UsageStatsResponse)
async def get_usage_stats(
    user_id: CurrentUserId,
    billing_service: BillingService = Depends(get_billing_service),
) -> UsageStatsResponse:
    """Get current usage statistics for the user."""
    logger.info("Computing billing usage stats", extra={"user_id": str(user_id)})
    usage = await billing_service.get_usage_stats(user_id)

    logger.info(
        "Computed usage stats",
        extra={
            "user_id": str(user_id),
            "projects_count": usage.projects_count,
            "storage_used_bytes": usage.storage_used_bytes,
            "monthly_spend": usage.monthly_spend,
        },
    )
    return UsageStatsResponse(**serialize_usage_stats(usage))


@router.get("/api-access", response_model=ApiAccessResponse)
async def get_api_access(
    user_id: CurrentUserId,
    billing_service: BillingService = Depends(get_billing_service),
) -> ApiAccessResponse:
    logger.info("Computing API access details", extra={"user_id": str(user_id)})
    access = await billing_service.get_api_access(user_id)

    logger.info(
        "Computed API access details",
        extra={
            "user_id": str(user_id),
            "projects_count": access.projects_count,
            "storage_used_bytes": access.storage_used_bytes,
        },
    )
    return ApiAccessResponse(**serialize_api_access(access))
