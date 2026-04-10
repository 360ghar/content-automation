"""Pipeline cost tracker — accumulates costs per provider and phase."""

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class CostEntry:
    provider: str
    phase: str
    operation: str
    amount: float
    unit: str = "usd"
    tokens_in: int = 0
    tokens_out: int = 0


class CostTracker:
    """Tracks running cost totals for a pipeline execution."""

    def __init__(self) -> None:
        self._entries: list[CostEntry] = []
        self._total: float = 0.0

    def record(
        self,
        provider: str,
        phase: str,
        operation: str,
        amount: float,
        tokens_in: int = 0,
        tokens_out: int = 0,
    ) -> None:
        entry = CostEntry(
            provider=provider,
            phase=phase,
            operation=operation,
            amount=amount,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )
        self._entries.append(entry)
        self._total += amount
        logger.debug(
            "Cost recorded: provider=%s phase=%s op=%s amount=%.4f total=%.4f",
            provider,
            phase,
            operation,
            amount,
            self._total,
        )

    @property
    def total(self) -> float:
        return self._total

    def total_for_phase(self, phase: str) -> float:
        return sum(e.amount for e in self._entries if e.phase == phase)

    def total_for_provider(self, provider: str) -> float:
        return sum(e.amount for e in self._entries if e.provider == provider)

    def summary(self) -> dict:
        by_phase: dict[str, float] = {}
        by_provider: dict[str, float] = {}
        for entry in self._entries:
            by_phase[entry.phase] = by_phase.get(entry.phase, 0) + entry.amount
            by_provider[entry.provider] = by_provider.get(entry.provider, 0) + entry.amount
        return {
            "total": self._total,
            "by_phase": by_phase,
            "by_provider": by_provider,
            "entry_count": len(self._entries),
        }

    def to_dict(self) -> dict:
        return {
            "total": self._total,
            "entries": [
                {
                    "provider": e.provider,
                    "phase": e.phase,
                    "operation": e.operation,
                    "amount": e.amount,
                    "tokens_in": e.tokens_in,
                    "tokens_out": e.tokens_out,
                }
                for e in self._entries
            ],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CostTracker":
        """Restore a CostTracker from a previously serialised ``to_dict()`` payload.

        Used when resuming a pipeline from a persisted bundle so that accumulated
        costs are not lost on restart.
        """
        tracker = cls()
        for entry in data.get("entries", []):
            try:
                tracker._entries.append(
                    CostEntry(
                        provider=str(entry.get("provider") or ""),
                        phase=str(entry.get("phase") or ""),
                        operation=str(entry.get("operation") or ""),
                        amount=float(entry.get("amount") or 0),
                        tokens_in=int(entry.get("tokens_in") or 0),
                        tokens_out=int(entry.get("tokens_out") or 0),
                    )
                )
                tracker._total += float(entry.get("amount") or 0)
            except Exception:
                logger.debug("Skipping malformed cost entry during restore: %s", entry)
        return tracker
