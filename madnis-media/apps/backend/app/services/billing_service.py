from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Mapping
from uuid import UUID

from app.core.exceptions import MadnisMediaException, NotFoundError, ValidationError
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
from app.models import InvoiceStatus, SubscriptionStatus

DEFAULT_PLAN_LIMITS = {
    "max_projects": 3,
    "storage_gb": 5,
}
PRACTICAL_UNLIMITED_STORAGE_BYTES = 100 * 1024 * 1024 * 1024


@dataclass(slots=True)
class BillingUsageStats:
    projects_count: int
    storage_used_bytes: int
    storage_limit_bytes: int
    monthly_spend: int

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)


@dataclass(slots=True)
class BillingApiAccess:
    key_based_access_enabled: bool
    keys_issued: int
    requests_per_minute: int
    max_concurrent_jobs: int
    projects_count: int
    storage_used_bytes: int
    storage_limit_bytes: int

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)


class BillingConflictError(MadnisMediaException):
    status_code = 409
    error_code = "BILLING_CONFLICT"

    def __init__(self, message: str):
        super().__init__(message)


def _mapping_dict(value: Mapping[str, Any] | dict[str, Any] | None) -> dict[str, Any]:
    if value is None:
        return {}
    return dict(value)


def serialize_plan_record(plan: Mapping[str, Any] | dict[str, Any]) -> dict[str, Any]:
    source = _mapping_dict(plan)
    return {
        "id": str(source.get("id")),
        "name": source.get("name", ""),
        "tier": source.get("tier", ""),
        "description": source.get("description"),
        "price_monthly": source.get("price_monthly", 0),
        "price_yearly": source.get("price_yearly", 0),
        "currency": source.get("currency", "usd"),
        "features": source.get("features", []),
        "limits": source.get("limits", {}),
    }


def serialize_subscription_record(sub: Mapping[str, Any] | dict[str, Any]) -> dict[str, Any]:
    source = _mapping_dict(sub)
    plan = source.get("plan")
    return {
        "id": str(source.get("id")),
        "user_id": str(source.get("user_id")),
        "plan_id": str(source.get("plan_id")),
        "plan": serialize_plan_record(plan) if isinstance(plan, Mapping) else None,
        "status": source.get("status", ""),
        "current_period_start": source.get("current_period_start"),
        "current_period_end": source.get("current_period_end"),
        "cancel_at_period_end": source.get("cancel_at_period_end", False),
        "canceled_at": source.get("canceled_at"),
        "trial_start": source.get("trial_start"),
        "trial_end": source.get("trial_end"),
        "created_at": source.get("created_at", ""),
        "updated_at": source.get("updated_at", ""),
    }


def serialize_payment_method_record(
    payment_method: Mapping[str, Any] | dict[str, Any],
) -> dict[str, Any]:
    source = _mapping_dict(payment_method)
    return {
        "id": str(source.get("id")),
        "user_id": str(source.get("user_id")),
        "type": source.get("type", "card"),
        "brand": source.get("brand"),
        "last_four": source.get("last_four"),
        "expiry_month": source.get("expiry_month"),
        "expiry_year": source.get("expiry_year"),
        "is_default": source.get("is_default", False),
        "billing_name": source.get("billing_name"),
        "created_at": source.get("created_at", ""),
        "updated_at": source.get("updated_at", ""),
    }


def serialize_invoice_record(invoice: Mapping[str, Any] | dict[str, Any]) -> dict[str, Any]:
    source = _mapping_dict(invoice)
    subscription_id = source.get("subscription_id")
    return {
        "id": str(source.get("id")),
        "user_id": str(source.get("user_id")),
        "subscription_id": str(subscription_id) if subscription_id else None,
        "amount": source.get("amount", 0),
        "currency": source.get("currency", "usd"),
        "status": source.get("status", ""),
        "description": source.get("description"),
        "invoice_number": source.get("invoice_number"),
        "invoice_date": source.get("invoice_date", ""),
        "period_start": source.get("period_start"),
        "period_end": source.get("period_end"),
        "paid_at": source.get("paid_at"),
        "pdf_url": source.get("pdf_url"),
        "created_at": source.get("created_at", ""),
    }


def serialize_invoice_page(invoice_page: Mapping[str, Any] | dict[str, Any]) -> dict[str, Any]:
    source = _mapping_dict(invoice_page)
    raw_items = source.get("items")
    items = raw_items if isinstance(raw_items, list) else []
    return {
        "items": [serialize_invoice_record(item) for item in items if isinstance(item, Mapping)],
        "total": int(source.get("total", 0)),
        "page": int(source.get("page", 1)),
        "page_size": int(source.get("page_size", 20)),
        "pages": int(source.get("pages", 0)),
    }


def serialize_usage_stats(usage: BillingUsageStats) -> dict[str, int]:
    return {
        "projects_count": usage.projects_count,
        "storage_used_bytes": usage.storage_used_bytes,
        "storage_limit_bytes": usage.storage_limit_bytes,
        "monthly_spend": usage.monthly_spend,
    }


def serialize_api_access(access: BillingApiAccess) -> dict[str, int | bool]:
    return {
        "key_based_access_enabled": access.key_based_access_enabled,
        "keys_issued": access.keys_issued,
        "requests_per_minute": access.requests_per_minute,
        "max_concurrent_jobs": access.max_concurrent_jobs,
        "projects_count": access.projects_count,
        "storage_used_bytes": access.storage_used_bytes,
        "storage_limit_bytes": access.storage_limit_bytes,
    }


class BillingService:
    def __init__(
        self,
        *,
        sub_repo: SubscriptionRepository | Any = get_subscription_repository(),
        plan_repo: SubscriptionPlanRepository | Any = get_subscription_plan_repository(),
        payment_method_repo: PaymentMethodRepository | Any = get_payment_method_repository(),
        project_repo: ProjectRepository | Any = get_project_repository(),
        asset_repo: AssetRepository | Any = get_asset_repository(),
        invoice_repo: InvoiceRepository | Any = get_invoice_repository(),
        now_provider: Callable[[], datetime] | None = None,
    ) -> None:
        self.sub_repo = sub_repo
        self.plan_repo = plan_repo
        self.payment_method_repo = payment_method_repo
        self.project_repo = project_repo
        self.asset_repo = asset_repo
        self.invoice_repo = invoice_repo
        self.now_provider = now_provider or (lambda: datetime.now(timezone.utc))

    async def list_plans(self) -> list[dict[str, Any]]:
        return await self.plan_repo.get_active_plans()

    async def get_plan_by_tier(self, tier: str) -> dict[str, Any]:
        plan = await self.plan_repo.get_by_tier(tier)
        if not plan:
            raise NotFoundError(
                message=f"Plan with tier '{tier}' not found",
                resource_type="billing_plan",
                resource_id=tier,
            )
        return plan

    async def get_current_subscription(self, user_id: UUID) -> dict[str, Any] | None:
        return await self.sub_repo.get_active_subscription(user_id)

    async def create_subscription(
        self,
        user_id: UUID,
        plan_id: str,
        payment_method_id: str | None = None,
        billing_interval: str = "monthly",
    ) -> dict[str, Any]:
        plan_uuid = self._parse_uuid(plan_id, "Invalid plan_id format")
        plan = await self.plan_repo.get_by_id(plan_uuid)
        if not plan:
            raise NotFoundError("Plan not found", resource_type="plan", resource_id=plan_id)

        existing = await self.sub_repo.get_active_subscription(user_id)
        if existing:
            raise BillingConflictError("User already has an active subscription")

        now = self.now_provider()
        period_days = self._get_period_days(billing_interval)
        subscription_data = {
            "user_id": str(user_id),
            "plan_id": str(plan_uuid),
            "status": "active",
            "current_period_start": now.isoformat(),
            "current_period_end": (now + timedelta(days=period_days)).isoformat(),
        }
        if payment_method_id is not None:
            payment_method_uuid = self._parse_uuid(
                payment_method_id,
                "Invalid payment_method_id format",
            )
            await self._ensure_owned_payment_method(user_id, str(payment_method_uuid))
            subscription_data["payment_method_id"] = str(payment_method_uuid)
        return await self.sub_repo.create(subscription_data)

    async def update_subscription(
        self,
        user_id: UUID,
        *,
        plan_id: str | None = None,
        cancel_at_period_end: bool | None = None,
    ) -> dict[str, Any]:
        subscription = await self.sub_repo.get_active_subscription(user_id)
        if not subscription:
            raise NotFoundError("No active subscription found", resource_type="subscription")

        subscription_id = UUID(str(subscription["id"]))
        updated_subscription = subscription

        if cancel_at_period_end is not None:
            updated_subscription = await self.sub_repo.cancel_subscription(
                subscription_id,
                cancel_at_period_end,
            )

        if plan_id is not None:
            plan_uuid = self._parse_uuid(plan_id, "Invalid plan_id format")
            target_plan = await self.plan_repo.get_by_id(plan_uuid)
            if not target_plan:
                raise NotFoundError("Plan not found", resource_type="plan", resource_id=plan_id)
            updated_subscription = await self.sub_repo.update(
                subscription_id,
                {"plan_id": str(plan_uuid)},
            )

        return updated_subscription

    async def cancel_subscription_immediately(self, user_id: UUID) -> None:
        subscription = await self.sub_repo.get_active_subscription(user_id)
        if not subscription:
            raise NotFoundError("No active subscription found", resource_type="subscription")

        subscription_id = UUID(str(subscription["id"]))
        await self.sub_repo.update_status(subscription_id, SubscriptionStatus.canceled.value)

    async def list_payment_methods(self, user_id: UUID) -> list[dict[str, Any]]:
        return await self.payment_method_repo.get_by_user(user_id)

    async def create_payment_method(self, user_id: UUID, data: dict[str, Any]) -> dict[str, Any]:
        return await self.payment_method_repo.create_payment_method(user_id, data)

    async def delete_payment_method(self, user_id: UUID, payment_method_id: str) -> None:
        payment_method_uuid = self._parse_uuid(
            payment_method_id,
            "Invalid payment_method_id format",
        )
        await self._ensure_owned_payment_method(user_id, payment_method_id)
        await self.payment_method_repo.delete(payment_method_uuid)

    async def set_default_payment_method(
        self,
        user_id: UUID,
        payment_method_id: str,
    ) -> dict[str, Any]:
        payment_method_uuid = self._parse_uuid(
            payment_method_id,
            "Invalid payment_method_id format",
        )
        await self._ensure_owned_payment_method(user_id, payment_method_id)
        return await self.payment_method_repo.set_default(payment_method_uuid, user_id)

    async def list_invoices(
        self,
        user_id: UUID,
        *,
        page: int,
        page_size: int,
    ) -> dict[str, Any]:
        offset = (page - 1) * page_size
        invoices = await self.invoice_repo.get_by_user(user_id, limit=page_size, offset=offset)
        total = await self.invoice_repo.count({"user_id": str(user_id)})
        return {
            "items": invoices,
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": (total + page_size - 1) // page_size,
        }

    async def get_recent_invoices(self, user_id: UUID, *, limit: int) -> list[dict[str, Any]]:
        return await self.invoice_repo.get_recent(user_id, limit=limit)

    async def get_usage_stats(self, user_id: UUID) -> BillingUsageStats:
        subscription = await self.sub_repo.get_active_subscription(user_id)
        limits = self._plan_limits(subscription)
        projects_count, storage_used_bytes = await self._storage_summary(user_id)

        return BillingUsageStats(
            projects_count=projects_count,
            storage_used_bytes=storage_used_bytes,
            storage_limit_bytes=self._storage_limit_bytes(limits),
            monthly_spend=await self._monthly_spend(user_id),
        )

    async def get_api_access(self, user_id: UUID) -> BillingApiAccess:
        subscription = await self.sub_repo.get_active_subscription(user_id)
        tier = self._subscription_tier(subscription)
        limits = self._plan_limits(subscription)
        projects_count, storage_used_bytes = await self._storage_summary(user_id)
        requests_per_minute, max_concurrent_jobs = self._tier_api_limits(tier)

        return BillingApiAccess(
            key_based_access_enabled=tier in {"pro", "enterprise"},
            keys_issued=0,
            requests_per_minute=requests_per_minute,
            max_concurrent_jobs=max_concurrent_jobs,
            projects_count=projects_count,
            storage_used_bytes=storage_used_bytes,
            storage_limit_bytes=self._storage_limit_bytes(limits),
        )

    def _parse_uuid(self, raw_value: str, message: str) -> UUID:
        try:
            return UUID(raw_value)
        except ValueError as exc:
            raise ValidationError(message) from exc

    @staticmethod
    def _get_period_days(billing_interval: str) -> int:
        """Derive the subscription period in days from the billing interval.

        Supported values: "monthly" (30 days), "yearly" (365 days).
        Falls back to 30 days for backward compatibility with unknown values.
        """
        if billing_interval == "yearly":
            return 365
        return 30  # Default to monthly for backward compatibility

    async def _ensure_owned_payment_method(self, user_id: UUID, payment_method_id: str) -> None:
        methods = await self.payment_method_repo.get_by_user(user_id)
        if not any(str(method.get("id")) == payment_method_id for method in methods):
            raise NotFoundError(
                "Payment method not found",
                resource_type="payment_method",
                resource_id=payment_method_id,
            )

    def _plan_limits(self, subscription: dict[str, Any] | None) -> dict[str, Any]:
        limits = dict(DEFAULT_PLAN_LIMITS)
        if subscription and isinstance(subscription.get("plan"), dict):
            plan_limits = subscription["plan"].get("limits")
            if isinstance(plan_limits, dict):
                limits.update(plan_limits)
        return limits

    def _subscription_tier(self, subscription: dict[str, Any] | None) -> str:
        if subscription and isinstance(subscription.get("plan"), dict):
            return str(subscription["plan"].get("tier") or "free")
        return "free"

    async def _storage_summary(self, user_id: UUID) -> tuple[int, int]:
        projects_count = await self.project_repo.count({"user_id": str(user_id)})
        projects = await self.project_repo.get_by_user(user_id, limit=1000, offset=0)
        project_ids = self._project_uuids(projects)

        storage_used_bytes = 0
        for asset in await self.asset_repo.get_by_projects(project_ids):
            metadata = asset.get("metadata")
            if not isinstance(metadata, dict):
                metadata = {}
            raw_file_size = metadata.get("file_size") or asset.get("file_size") or 0
            try:
                storage_used_bytes += int(raw_file_size)
            except (TypeError, ValueError):
                continue

        return projects_count, storage_used_bytes

    def _project_uuids(self, projects: list[dict[str, Any]]) -> list[UUID]:
        project_ids: list[UUID] = []
        for project in projects:
            raw_project_id = project.get("id")
            if not raw_project_id:
                continue
            try:
                project_ids.append(UUID(str(raw_project_id)))
            except ValueError:
                continue
        return project_ids

    async def _monthly_spend(self, user_id: UUID) -> int:
        invoices = await self.invoice_repo.get_by_user(user_id, limit=1000, offset=0)
        now = self.now_provider()
        monthly_spend = 0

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

        return monthly_spend

    def _storage_limit_bytes(self, limits: dict[str, Any]) -> int:
        storage_limit_gb = limits.get("storage_gb", DEFAULT_PLAN_LIMITS["storage_gb"])
        if storage_limit_gb == -1:
            return PRACTICAL_UNLIMITED_STORAGE_BYTES
        return int(storage_limit_gb) * 1024 * 1024 * 1024

    def _tier_api_limits(self, tier: str) -> tuple[int, int]:
        if tier == "enterprise":
            return 600, 10
        if tier == "pro":
            return 120, 3
        return 30, 1


_billing_service: BillingService | None = None


def get_billing_service() -> BillingService:
    global _billing_service
    if _billing_service is None:
        _billing_service = BillingService()
    return _billing_service
