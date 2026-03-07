from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, CurrentUserId
from app.db.repository import (
    AssetRepository,
    InvoiceRepository,
    PaymentMethodRepository,
    ProjectRepository,
    SubscriptionPlanRepository,
    SubscriptionRepository,
    get_asset_repository,
    get_invoice_repository,
    get_payment_method_repository,
    get_project_repository,
    get_subscription_plan_repository,
    get_subscription_repository,
)
from app.models import (
    InvoiceStatus,
    PaymentMethodType,
    SubscriptionStatus,
    SubscriptionTier,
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
# HELPER FUNCTIONS
# ============================================================================


def serialize_plan(plan: dict[str, Any]) -> PlanResponse:
    return PlanResponse(
        id=str(plan.get("id")),
        name=plan.get("name", ""),
        tier=plan.get("tier", ""),
        description=plan.get("description"),
        price_monthly=plan.get("price_monthly", 0),
        price_yearly=plan.get("price_yearly", 0),
        currency=plan.get("currency", "usd"),
        features=plan.get("features", []),
        limits=plan.get("limits", {}),
    )


def serialize_subscription(sub: dict[str, Any]) -> SubscriptionResponse:
    plan = sub.get("plan")
    return SubscriptionResponse(
        id=str(sub.get("id")),
        user_id=str(sub.get("user_id")),
        plan_id=str(sub.get("plan_id")),
        plan=serialize_plan(plan) if plan else None,
        status=sub.get("status", ""),
        current_period_start=sub.get("current_period_start"),
        current_period_end=sub.get("current_period_end"),
        cancel_at_period_end=sub.get("cancel_at_period_end", False),
        canceled_at=sub.get("canceled_at"),
        trial_start=sub.get("trial_start"),
        trial_end=sub.get("trial_end"),
        created_at=sub.get("created_at", ""),
        updated_at=sub.get("updated_at", ""),
    )


def serialize_payment_method(pm: dict[str, Any]) -> PaymentMethodResponse:
    return PaymentMethodResponse(
        id=str(pm.get("id")),
        user_id=str(pm.get("user_id")),
        type=pm.get("type", "card"),
        brand=pm.get("brand"),
        last_four=pm.get("last_four"),
        expiry_month=pm.get("expiry_month"),
        expiry_year=pm.get("expiry_year"),
        is_default=pm.get("is_default", False),
        billing_name=pm.get("billing_name"),
        created_at=pm.get("created_at", ""),
        updated_at=pm.get("updated_at", ""),
    )


def serialize_invoice(inv: dict[str, Any]) -> InvoiceResponse:
    return InvoiceResponse(
        id=str(inv.get("id")),
        user_id=str(inv.get("user_id")),
        subscription_id=str(inv.get("subscription_id")) if inv.get("subscription_id") else None,
        amount=inv.get("amount", 0),
        currency=inv.get("currency", "usd"),
        status=inv.get("status", ""),
        description=inv.get("description"),
        invoice_number=inv.get("invoice_number"),
        invoice_date=inv.get("invoice_date", ""),
        period_start=inv.get("period_start"),
        period_end=inv.get("period_end"),
        paid_at=inv.get("paid_at"),
        pdf_url=inv.get("pdf_url"),
        created_at=inv.get("created_at", ""),
    )


# ============================================================================
# API ENDPOINTS - PLANS
# ============================================================================


@router.get("/plans", response_model=list[PlanResponse])
async def list_plans(
    plan_repo: SubscriptionPlanRepository = Depends(get_subscription_plan_repository),
) -> list[PlanResponse]:
    """List all active subscription plans."""
    logger.info("Listing active subscription plans")
    plans = await plan_repo.get_active_plans()
    logger.info("Listed active subscription plans", extra={"count": len(plans)})
    return [serialize_plan(p) for p in plans]


@router.get("/plans/{tier}", response_model=PlanResponse)
async def get_plan_by_tier(
    tier: SubscriptionTier,
    plan_repo: SubscriptionPlanRepository = Depends(get_subscription_plan_repository),
) -> PlanResponse:
    """Get a specific plan by tier."""
    logger.info("Fetching plan by tier", extra={"tier": tier.value})
    plan = await plan_repo.get_by_tier(tier.value)
    if not plan:
        logger.warning("Plan tier not found", extra={"tier": tier.value})
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Plan with tier '{tier}' not found",
        )
    logger.debug("Plan tier fetched", extra={"tier": tier.value})
    return serialize_plan(plan)


# ============================================================================
# API ENDPOINTS - SUBSCRIPTIONS
# ============================================================================


@router.get("/subscription", response_model=SubscriptionResponse | None)
async def get_current_subscription(
    user_id: CurrentUserId,
    sub_repo: SubscriptionRepository = Depends(get_subscription_repository),
) -> SubscriptionResponse | None:
    """Get the current user's active subscription."""
    logger.info("Fetching current subscription", extra={"user_id": str(user_id)})
    subscription = await sub_repo.get_active_subscription(user_id)
    if not subscription:
        logger.info("No active subscription found", extra={"user_id": str(user_id)})
        return None
    logger.debug("Active subscription fetched", extra={"user_id": str(user_id)})
    return serialize_subscription(subscription)


@router.post("/subscription", response_model=SubscriptionResponse)
async def create_subscription(
    request: CreateSubscriptionRequest,
    user_id: CurrentUserId,
    user: CurrentUser,
    sub_repo: SubscriptionRepository = Depends(get_subscription_repository),
    plan_repo: SubscriptionPlanRepository = Depends(get_subscription_plan_repository),
) -> SubscriptionResponse:
    """Create a new subscription for the current user."""
    logger.info(
        "Creating subscription",
        extra={"user_id": str(user_id), "plan_id": request.plan_id},
    )
    # Verify the plan exists
    try:
        plan_uuid = UUID(request.plan_id)
    except ValueError:
        logger.warning(
            "Invalid plan_id format on subscription create", extra={"plan_id": request.plan_id}
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid plan_id format",
        )

    plan = await plan_repo.get_by_id(plan_uuid)
    if not plan:
        logger.warning("Subscription plan not found", extra={"plan_id": request.plan_id})
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found",
        )

    # Check if user already has an active subscription
    existing = await sub_repo.get_active_subscription(user_id)
    if existing:
        logger.warning("User already has active subscription", extra={"user_id": str(user_id)})
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already has an active subscription",
        )

    # Create the subscription
    subscription_data = {
        "user_id": str(user_id),
        "plan_id": str(plan_uuid),
        "status": "active",
        "current_period_start": datetime.now(timezone.utc).isoformat(),
        "current_period_end": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat(),
    }

    subscription = await sub_repo.create(subscription_data)
    logger.info(
        "Subscription created",
        extra={"user_id": str(user_id), "subscription_id": str(subscription.get("id"))},
    )
    return serialize_subscription(subscription)


@router.patch("/subscription", response_model=SubscriptionResponse)
async def update_subscription(
    request: UpdateSubscriptionRequest,
    user_id: CurrentUserId,
    sub_repo: SubscriptionRepository = Depends(get_subscription_repository),
    plan_repo: SubscriptionPlanRepository = Depends(get_subscription_plan_repository),
) -> SubscriptionResponse:
    """Update the current user's subscription."""
    logger.info("Updating subscription", extra={"user_id": str(user_id)})
    subscription = await sub_repo.get_active_subscription(user_id)
    if not subscription:
        logger.warning("No active subscription to update", extra={"user_id": str(user_id)})
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active subscription found",
        )

    subscription_id = UUID(subscription["id"])

    # Handle cancellation
    if request.cancel_at_period_end is not None:
        logger.debug(
            "Updating cancel_at_period_end",
            extra={"user_id": str(user_id), "cancel_at_period_end": request.cancel_at_period_end},
        )
        subscription = await sub_repo.cancel_subscription(
            subscription_id, request.cancel_at_period_end
        )

    # Handle plan change
    if request.plan_id is not None:
        try:
            plan_uuid = UUID(request.plan_id)
        except ValueError:
            logger.warning(
                "Invalid plan_id format on subscription update", extra={"plan_id": request.plan_id}
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid plan_id format",
            )
        target_plan = await plan_repo.get_by_id(plan_uuid)
        if not target_plan:
            logger.warning(
                "Subscription update rejected: plan not found",
                extra={"user_id": str(user_id), "plan_id": str(plan_uuid)},
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Plan not found",
            )
        subscription = await sub_repo.update(subscription_id, {"plan_id": str(plan_uuid)})

    logger.info("Subscription updated", extra={"user_id": str(user_id)})
    return serialize_subscription(subscription)


@router.delete("/subscription")
async def cancel_subscription_immediately(
    user_id: CurrentUserId,
    sub_repo: SubscriptionRepository = Depends(get_subscription_repository),
) -> dict[str, str]:
    """Immediately cancel the current user's subscription."""
    logger.info("Cancelling subscription immediately", extra={"user_id": str(user_id)})
    subscription = await sub_repo.get_active_subscription(user_id)
    if not subscription:
        logger.warning("No active subscription to cancel", extra={"user_id": str(user_id)})
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active subscription found",
        )

    subscription_id = UUID(subscription["id"])
    await sub_repo.update_status(subscription_id, SubscriptionStatus.canceled.value)

    logger.info("Subscription cancelled", extra={"user_id": str(user_id)})
    return {"message": "Subscription canceled successfully"}


# ============================================================================
# API ENDPOINTS - PAYMENT METHODS
# ============================================================================


@router.get("/payment-methods", response_model=list[PaymentMethodResponse])
async def list_payment_methods(
    user_id: CurrentUserId,
    pm_repo: PaymentMethodRepository = Depends(get_payment_method_repository),
) -> list[PaymentMethodResponse]:
    """List all payment methods for the current user."""
    logger.info("Listing payment methods", extra={"user_id": str(user_id)})
    methods = await pm_repo.get_by_user(user_id)
    logger.info("Listed payment methods", extra={"user_id": str(user_id), "count": len(methods)})
    return [serialize_payment_method(m) for m in methods]


@router.post("/payment-methods", response_model=PaymentMethodResponse)
async def create_payment_method(
    request: CreatePaymentMethodRequest,
    user_id: CurrentUserId,
    pm_repo: PaymentMethodRepository = Depends(get_payment_method_repository),
) -> PaymentMethodResponse:
    """Add a new payment method for the current user."""
    logger.info(
        "Creating payment method", extra={"user_id": str(user_id), "type": request.type.value}
    )
    data = request.model_dump(exclude_unset=True)
    payment_method = await pm_repo.create_payment_method(user_id, data)
    logger.info(
        "Payment method created", extra={"payment_method_id": str(payment_method.get("id"))}
    )
    return serialize_payment_method(payment_method)


@router.delete("/payment-methods/{payment_method_id}")
async def delete_payment_method(
    payment_method_id: str,
    user_id: CurrentUserId,
    pm_repo: PaymentMethodRepository = Depends(get_payment_method_repository),
) -> dict[str, str]:
    """Delete a payment method."""
    logger.info(
        "Deleting payment method",
        extra={"user_id": str(user_id), "payment_method_id": payment_method_id},
    )
    try:
        pm_uuid = UUID(payment_method_id)
    except ValueError:
        logger.warning(
            "Invalid payment_method_id format", extra={"payment_method_id": payment_method_id}
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid payment_method_id format",
        )

    # Verify ownership
    methods = await pm_repo.get_by_user(user_id)
    if not any(str(m["id"]) == payment_method_id for m in methods):
        logger.warning(
            "Payment method not found for deletion", extra={"payment_method_id": payment_method_id}
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment method not found",
        )

    await pm_repo.delete(pm_uuid)
    logger.info("Payment method deleted", extra={"payment_method_id": payment_method_id})
    return {"message": "Payment method deleted successfully"}


@router.patch("/payment-methods/{payment_method_id}/default", response_model=PaymentMethodResponse)
async def set_default_payment_method(
    payment_method_id: str,
    user_id: CurrentUserId,
    pm_repo: PaymentMethodRepository = Depends(get_payment_method_repository),
) -> PaymentMethodResponse:
    """Set a payment method as the default."""
    logger.info(
        "Setting default payment method",
        extra={"user_id": str(user_id), "payment_method_id": payment_method_id},
    )
    try:
        pm_uuid = UUID(payment_method_id)
    except ValueError:
        logger.warning(
            "Invalid payment_method_id format", extra={"payment_method_id": payment_method_id}
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid payment_method_id format",
        )

    # Verify ownership
    methods = await pm_repo.get_by_user(user_id)
    if not any(str(m["id"]) == payment_method_id for m in methods):
        logger.warning(
            "Payment method not found for set-default",
            extra={"payment_method_id": payment_method_id},
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment method not found",
        )

    payment_method = await pm_repo.set_default(pm_uuid, user_id)
    logger.info("Default payment method set", extra={"payment_method_id": payment_method_id})
    return serialize_payment_method(payment_method)


# ============================================================================
# API ENDPOINTS - INVOICES
# ============================================================================


@router.get("/invoices", response_model=PaginatedInvoicesResponse)
async def list_invoices(
    user_id: CurrentUserId,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    invoice_repo: InvoiceRepository = Depends(get_invoice_repository),
) -> PaginatedInvoicesResponse:
    """List invoices for the current user with pagination."""
    logger.info(
        "Listing invoices",
        extra={"user_id": str(user_id), "page": page, "page_size": page_size},
    )
    offset = (page - 1) * page_size

    invoices = await invoice_repo.get_by_user(user_id, limit=page_size, offset=offset)
    total = await invoice_repo.count({"user_id": str(user_id)})

    total_pages = (total + page_size - 1) // page_size

    logger.info(
        "Listed invoices", extra={"user_id": str(user_id), "count": len(invoices), "total": total}
    )
    return PaginatedInvoicesResponse(
        items=[serialize_invoice(i) for i in invoices],
        total=total,
        page=page,
        page_size=page_size,
        pages=total_pages,
    )


@router.get("/invoices/recent", response_model=list[InvoiceResponse])
async def get_recent_invoices(
    user_id: CurrentUserId,
    limit: int = Query(10, ge=1, le=50),
    invoice_repo: InvoiceRepository = Depends(get_invoice_repository),
) -> list[InvoiceResponse]:
    """Get recent invoices for the current user."""
    logger.info("Fetching recent invoices", extra={"user_id": str(user_id), "limit": limit})
    invoices = await invoice_repo.get_recent(user_id, limit=limit)
    logger.debug("Fetched recent invoices", extra={"user_id": str(user_id), "count": len(invoices)})
    return [serialize_invoice(i) for i in invoices]


# ============================================================================
# API ENDPOINTS - USAGE STATS
# ============================================================================


@router.get("/usage", response_model=UsageStatsResponse)
async def get_usage_stats(
    user_id: CurrentUserId,
    sub_repo: SubscriptionRepository = Depends(get_subscription_repository),
    plan_repo: SubscriptionPlanRepository = Depends(get_subscription_plan_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
    asset_repo: AssetRepository = Depends(get_asset_repository),
    invoice_repo: InvoiceRepository = Depends(get_invoice_repository),
) -> UsageStatsResponse:
    """Get current usage statistics for the user."""
    logger.info("Computing billing usage stats", extra={"user_id": str(user_id)})
    # Get user's subscription to determine limits
    subscription = await sub_repo.get_active_subscription(user_id)

    # Get plan limits
    limits = {"max_projects": 3, "storage_gb": 5}  # Default free plan limits
    if subscription and subscription.get("plan"):
        plan_limits = subscription["plan"].get("limits", {})
        limits.update(plan_limits)
    logger.debug("Resolved billing limits", extra={"user_id": str(user_id), "limits": limits})

    projects_count = await project_repo.count({"user_id": str(user_id)})

    projects = await project_repo.get_by_user(user_id, limit=1000, offset=0)
    logger.debug("Calculating storage usage", extra={"projects_count": len(projects)})
    project_uuids: list[UUID] = []
    for project in projects:
        project_id_raw = project.get("id")
        if not project_id_raw:
            continue
        try:
            project_uuids.append(UUID(str(project_id_raw)))
        except ValueError:
            continue

    storage_used_bytes = 0
    for asset in await asset_repo.get_by_projects(project_uuids):
        metadata = asset.get("metadata") or {}
        file_size = metadata.get("file_size") or asset.get("file_size") or 0
        try:
            storage_used_bytes += int(file_size)
        except (TypeError, ValueError):
            continue

    now = datetime.now(timezone.utc)
    monthly_spend = 0
    invoices = await invoice_repo.get_by_user(user_id, limit=1000, offset=0)
    logger.debug("Calculating monthly spend", extra={"invoice_count": len(invoices)})
    for invoice in invoices:
        if invoice.get("status") != InvoiceStatus.paid.value:
            continue

        raw_invoice_date = invoice.get("invoice_date")
        if not raw_invoice_date:
            continue

        try:
            invoice_date = datetime.fromisoformat(str(raw_invoice_date).replace("Z", "+00:00"))
        except ValueError:
            continue

        if invoice_date.year == now.year and invoice_date.month == now.month:
            try:
                monthly_spend += int(invoice.get("amount") or 0)
            except (TypeError, ValueError):
                continue

    storage_limit_gb = limits.get("storage_gb", 5)
    if storage_limit_gb == -1:  # Unlimited
        storage_limit_bytes = 100 * 1024 * 1024 * 1024  # 100GB as practical limit
    else:
        storage_limit_bytes = storage_limit_gb * 1024 * 1024 * 1024

    logger.info(
        "Computed usage stats",
        extra={
            "user_id": str(user_id),
            "projects_count": projects_count,
            "storage_used_bytes": storage_used_bytes,
            "monthly_spend": monthly_spend,
        },
    )
    return UsageStatsResponse(
        projects_count=projects_count,
        storage_used_bytes=storage_used_bytes,
        storage_limit_bytes=storage_limit_bytes,
        monthly_spend=monthly_spend,
    )


@router.get("/api-access", response_model=ApiAccessResponse)
async def get_api_access(
    user_id: CurrentUserId,
    sub_repo: SubscriptionRepository = Depends(get_subscription_repository),
    project_repo: ProjectRepository = Depends(get_project_repository),
    asset_repo: AssetRepository = Depends(get_asset_repository),
) -> ApiAccessResponse:
    logger.info("Computing API access details", extra={"user_id": str(user_id)})
    subscription = await sub_repo.get_active_subscription(user_id)

    tier = "free"
    limits: dict[str, Any] = {}
    if subscription and subscription.get("plan"):
        plan = subscription.get("plan") or {}
        tier = str(plan.get("tier") or "free")
        if isinstance(plan.get("limits"), dict):
            limits = plan["limits"]
    logger.debug("Resolved API access tier", extra={"user_id": str(user_id), "tier": tier})

    projects = await project_repo.get_by_user(user_id, limit=1000, offset=0)
    projects_count = len(projects)

    project_uuids: list[UUID] = []
    for project in projects:
        project_id_raw = project.get("id")
        if not project_id_raw:
            continue
        try:
            project_uuids.append(UUID(str(project_id_raw)))
        except ValueError:
            continue

    storage_used_bytes = 0
    for asset in await asset_repo.get_by_projects(project_uuids):
        metadata = asset.get("metadata") or {}
        file_size = metadata.get("file_size") or asset.get("file_size") or 0
        try:
            storage_used_bytes += int(file_size)
        except (TypeError, ValueError):
            continue

    storage_limit_gb = limits.get("storage_gb", 5)
    storage_limit_bytes = (
        100 * 1024 * 1024 * 1024
        if storage_limit_gb == -1
        else int(storage_limit_gb) * 1024 * 1024 * 1024
    )

    requests_per_minute = 30
    max_concurrent_jobs = 1
    if tier == "pro":
        requests_per_minute = 120
        max_concurrent_jobs = 3
    elif tier == "enterprise":
        requests_per_minute = 600
        max_concurrent_jobs = 10

    logger.info(
        "Computed API access details",
        extra={
            "user_id": str(user_id),
            "tier": tier,
            "projects_count": projects_count,
            "storage_used_bytes": storage_used_bytes,
        },
    )
    return ApiAccessResponse(
        key_based_access_enabled=tier in {"pro", "enterprise"},
        keys_issued=0,
        requests_per_minute=requests_per_minute,
        max_concurrent_jobs=max_concurrent_jobs,
        projects_count=projects_count,
        storage_used_bytes=storage_used_bytes,
        storage_limit_bytes=storage_limit_bytes,
    )
