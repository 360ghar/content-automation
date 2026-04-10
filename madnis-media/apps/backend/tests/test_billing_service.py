from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest

from app.core.exceptions import NotFoundError, ValidationError
from app.services.billing_service import (
    BillingApiAccess,
    BillingConflictError,
    BillingService,
    BillingUsageStats,
    serialize_api_access,
    serialize_invoice_page,
    serialize_subscription_record,
    serialize_usage_stats,
)


class FakeSubscriptionRepository:
    def __init__(self, active_subscription: dict | None = None):
        self.active_subscription = active_subscription
        self.created_payload: dict | None = None
        self.cancel_args: tuple[UUID, bool] | None = None
        self.updated_payload: tuple[UUID, dict] | None = None
        self.status_update: tuple[UUID, str] | None = None

    async def get_active_subscription(self, _user_id: UUID) -> dict | None:
        return self.active_subscription

    async def create(self, data: dict) -> dict:
        self.created_payload = data
        return {
            "id": str(uuid4()),
            **data,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    async def cancel_subscription(self, subscription_id: UUID, cancel_at_period_end: bool) -> dict:
        self.cancel_args = (subscription_id, cancel_at_period_end)
        return {
            "id": str(subscription_id),
            "plan_id": str(uuid4()),
            "user_id": str(uuid4()),
            "cancel_at_period_end": cancel_at_period_end,
            "status": "active",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    async def update(self, subscription_id: UUID, data: dict) -> dict:
        self.updated_payload = (subscription_id, data)
        return {
            "id": str(subscription_id),
            "plan_id": data.get("plan_id", str(uuid4())),
            "user_id": str(uuid4()),
            "cancel_at_period_end": False,
            "status": "active",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

    async def update_status(self, subscription_id: UUID, status_value: str) -> None:
        self.status_update = (subscription_id, status_value)


class FakePlanRepository:
    def __init__(self, plan: dict | None = None, plans: list[dict] | None = None):
        self.plan = plan
        self.plans = plans or ([] if plan is None else [plan])

    async def get_by_id(self, _plan_id: UUID) -> dict | None:
        return self.plan

    async def get_by_tier(self, _tier: str) -> dict | None:
        return self.plan

    async def get_active_plans(self) -> list[dict]:
        return self.plans


class FakeProjectRepository:
    def __init__(self, projects: list[dict]):
        self.projects = projects

    async def count(self, _filters: dict) -> int:
        return len(self.projects)

    async def get_by_user(self, _user_id: UUID, limit: int = 1000, offset: int = 0) -> list[dict]:
        _ = (limit, offset)
        return self.projects


class FakeAssetRepository:
    def __init__(self, assets: list[dict]):
        self.assets = assets
        self.requested_project_ids: list[UUID] = []

    async def get_by_projects(self, project_ids: list[UUID]) -> list[dict]:
        self.requested_project_ids = project_ids
        return self.assets


class FakeInvoiceRepository:
    def __init__(self, invoices: list[dict]):
        self.invoices = invoices

    async def get_by_user(self, _user_id: UUID, limit: int = 1000, offset: int = 0) -> list[dict]:
        _ = (limit, offset)
        return self.invoices

    async def count(self, _filters: dict) -> int:
        return len(self.invoices)


class FakePaymentMethodRepository:
    def __init__(self, methods: list[dict] | None = None):
        self.methods = methods or []

    async def get_by_user(self, _user_id: UUID) -> list[dict]:
        return self.methods


def build_service(
    *,
    sub_repo: FakeSubscriptionRepository | None = None,
    plan_repo: FakePlanRepository | None = None,
    payment_method_repo: FakePaymentMethodRepository | None = None,
    project_repo: FakeProjectRepository | None = None,
    asset_repo: FakeAssetRepository | None = None,
    invoice_repo: FakeInvoiceRepository | None = None,
) -> BillingService:
    return BillingService(
        sub_repo=sub_repo or FakeSubscriptionRepository(),
        plan_repo=plan_repo or FakePlanRepository(),
        payment_method_repo=payment_method_repo or FakePaymentMethodRepository(),
        project_repo=project_repo or FakeProjectRepository([]),
        asset_repo=asset_repo or FakeAssetRepository([]),
        invoice_repo=invoice_repo or FakeInvoiceRepository([]),
    )


@pytest.mark.asyncio
async def test_get_usage_stats_applies_plan_limits_storage_usage_and_current_month_spend() -> None:
    user_id = uuid4()
    project_id = uuid4()
    now = datetime.now(timezone.utc)
    service = build_service(
        sub_repo=FakeSubscriptionRepository(
            active_subscription={
                "plan": {
                    "limits": {
                        "storage_gb": 20,
                    }
                }
            }
        ),
        project_repo=FakeProjectRepository(
            [
                {"id": str(project_id)},
                {"id": "not-a-uuid"},
            ]
        ),
        asset_repo=FakeAssetRepository(
            [
                {"metadata": {"file_size": "1024"}},
                {"file_size": 2048},
                {"metadata": {"file_size": "invalid"}},
            ]
        ),
        invoice_repo=FakeInvoiceRepository(
            [
                {
                    "status": "paid",
                    "invoice_date": now.isoformat(),
                    "amount": 500,
                },
                {
                    "status": "draft",
                    "invoice_date": now.isoformat(),
                    "amount": 700,
                },
                {
                    "status": "paid",
                    "invoice_date": (now - timedelta(days=40)).isoformat(),
                    "amount": 900,
                },
            ]
        ),
    )

    usage = await service.get_usage_stats(user_id)

    assert usage.projects_count == 2
    assert usage.storage_used_bytes == 3072
    assert usage.storage_limit_bytes == 20 * 1024 * 1024 * 1024
    assert usage.monthly_spend == 500


@pytest.mark.asyncio
async def test_get_api_access_maps_tier_features_and_unlimited_storage() -> None:
    user_id = uuid4()
    service = build_service(
        sub_repo=FakeSubscriptionRepository(
            active_subscription={
                "plan": {
                    "tier": "enterprise",
                    "limits": {"storage_gb": -1},
                }
            }
        ),
        project_repo=FakeProjectRepository([{"id": str(uuid4())}, {"id": str(uuid4())}]),
        asset_repo=FakeAssetRepository([{"file_size": 4096}]),
    )

    access = await service.get_api_access(user_id)

    assert access.key_based_access_enabled is True
    assert access.requests_per_minute == 600
    assert access.max_concurrent_jobs == 10
    assert access.projects_count == 2
    assert access.storage_used_bytes == 4096
    assert access.storage_limit_bytes == 100 * 1024 * 1024 * 1024


@pytest.mark.asyncio
async def test_create_subscription_rejects_invalid_plan_id() -> None:
    service = build_service()

    with pytest.raises(ValidationError, match="Invalid plan_id format"):
        await service.create_subscription(uuid4(), "not-a-uuid")


@pytest.mark.asyncio
async def test_create_subscription_rejects_duplicate_active_subscription() -> None:
    service = build_service(
        sub_repo=FakeSubscriptionRepository(active_subscription={"id": str(uuid4())}),
        plan_repo=FakePlanRepository(plan={"id": str(uuid4())}),
    )

    with pytest.raises(BillingConflictError, match="active subscription"):
        await service.create_subscription(uuid4(), str(uuid4()))


@pytest.mark.asyncio
async def test_create_subscription_preserves_payment_method_id() -> None:
    user_id = uuid4()
    payment_method_id = uuid4()
    sub_repo = FakeSubscriptionRepository()
    service = build_service(
        sub_repo=sub_repo,
        plan_repo=FakePlanRepository(plan={"id": str(uuid4())}),
        payment_method_repo=FakePaymentMethodRepository(
            methods=[{"id": str(payment_method_id), "user_id": str(user_id)}]
        ),
    )

    await service.create_subscription(
        user_id,
        str(uuid4()),
        payment_method_id=str(payment_method_id),
    )

    assert sub_repo.created_payload is not None
    assert sub_repo.created_payload["payment_method_id"] == str(payment_method_id)


@pytest.mark.asyncio
async def test_update_subscription_validates_target_plan_before_updating() -> None:
    subscription_id = uuid4()
    sub_repo = FakeSubscriptionRepository(active_subscription={"id": str(subscription_id)})
    service = build_service(
        sub_repo=sub_repo,
        plan_repo=FakePlanRepository(plan=None),
    )

    with pytest.raises(NotFoundError, match="Plan not found"):
        await service.update_subscription(uuid4(), plan_id=str(uuid4()))


def test_serialize_subscription_record_preserves_nested_plan_shape() -> None:
    subscription_id = uuid4()
    user_id = uuid4()
    plan_id = uuid4()

    serialized = serialize_subscription_record(
        {
            "id": subscription_id,
            "user_id": user_id,
            "plan_id": plan_id,
            "status": "active",
            "cancel_at_period_end": False,
            "created_at": "2026-03-13T00:00:00+00:00",
            "updated_at": "2026-03-13T00:00:00+00:00",
            "plan": {
                "id": plan_id,
                "name": "Pro",
                "tier": "pro",
                "price_monthly": 4900,
                "price_yearly": 49000,
                "currency": "usd",
                "features": ["Priority support"],
                "limits": {"storage_gb": 50},
            },
        }
    )

    assert serialized == {
        "id": str(subscription_id),
        "user_id": str(user_id),
        "plan_id": str(plan_id),
        "plan": {
            "id": str(plan_id),
            "name": "Pro",
            "tier": "pro",
            "description": None,
            "price_monthly": 4900,
            "price_yearly": 49000,
            "currency": "usd",
            "features": ["Priority support"],
            "limits": {"storage_gb": 50},
        },
        "status": "active",
        "current_period_start": None,
        "current_period_end": None,
        "cancel_at_period_end": False,
        "canceled_at": None,
        "trial_start": None,
        "trial_end": None,
        "created_at": "2026-03-13T00:00:00+00:00",
        "updated_at": "2026-03-13T00:00:00+00:00",
    }


def test_usage_access_and_invoice_page_serializers_return_plain_payloads() -> None:
    invoice_id = uuid4()
    user_id = uuid4()
    subscription_id = uuid4()

    invoice_page = serialize_invoice_page(
        {
            "items": [
                {
                    "id": invoice_id,
                    "user_id": user_id,
                    "subscription_id": subscription_id,
                    "amount": 2500,
                    "currency": "usd",
                    "status": "paid",
                    "invoice_date": "2026-03-01T00:00:00+00:00",
                    "created_at": "2026-03-01T00:00:00+00:00",
                }
            ],
            "total": 1,
            "page": 1,
            "page_size": 20,
            "pages": 1,
        }
    )
    usage = serialize_usage_stats(
        BillingUsageStats(
            projects_count=2,
            storage_used_bytes=4096,
            storage_limit_bytes=8192,
            monthly_spend=1999,
        )
    )
    access = serialize_api_access(
        BillingApiAccess(
            key_based_access_enabled=True,
            keys_issued=1,
            requests_per_minute=120,
            max_concurrent_jobs=3,
            projects_count=2,
            storage_used_bytes=4096,
            storage_limit_bytes=8192,
        )
    )

    assert invoice_page == {
        "items": [
            {
                "id": str(invoice_id),
                "user_id": str(user_id),
                "subscription_id": str(subscription_id),
                "amount": 2500,
                "currency": "usd",
                "status": "paid",
                "description": None,
                "invoice_number": None,
                "invoice_date": "2026-03-01T00:00:00+00:00",
                "period_start": None,
                "period_end": None,
                "paid_at": None,
                "pdf_url": None,
                "created_at": "2026-03-01T00:00:00+00:00",
            }
        ],
        "total": 1,
        "page": 1,
        "page_size": 20,
        "pages": 1,
    }
    assert usage == {
        "projects_count": 2,
        "storage_used_bytes": 4096,
        "storage_limit_bytes": 8192,
        "monthly_spend": 1999,
    }
    assert access == {
        "key_based_access_enabled": True,
        "keys_issued": 1,
        "requests_per_minute": 120,
        "max_concurrent_jobs": 3,
        "projects_count": 2,
        "storage_used_bytes": 4096,
        "storage_limit_bytes": 8192,
    }
