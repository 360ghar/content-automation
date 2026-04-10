"""Simple circuit breaker for external provider calls."""

import logging
import time
from enum import Enum

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    CLOSED = "closed"  # Normal operation, requests pass through
    OPEN = "open"  # Failing, skip provider
    HALF_OPEN = "half_open"  # Allow one probe request


class CircuitBreaker:
    """Per-provider circuit breaker with failure count tracking."""

    def __init__(
        self,
        failure_threshold: int = 3,
        recovery_timeout: float = 60.0,
        name: str = "unnamed",
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.name = name
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time: float = 0.0
        self._half_open_in_flight = False

    @property
    def state(self) -> CircuitState:
        if self._state == CircuitState.OPEN:
            if time.monotonic() - self._last_failure_time >= self.recovery_timeout:
                self._state = CircuitState.HALF_OPEN
                self._half_open_in_flight = False
        return self._state

    def allow_request(self) -> bool:
        current = self.state
        if current == CircuitState.CLOSED:
            return True
        if current == CircuitState.HALF_OPEN and not self._half_open_in_flight:
            self._half_open_in_flight = True
            return True
        return False

    def record_success(self) -> None:
        if self._state in (CircuitState.HALF_OPEN, CircuitState.OPEN):
            logger.info("[CircuitBreaker:%s] Recovered, closing circuit", self.name)
        self._failure_count = 0
        self._state = CircuitState.CLOSED
        self._half_open_in_flight = False

    def record_failure(self) -> None:
        self._failure_count += 1
        self._last_failure_time = time.monotonic()
        self._half_open_in_flight = False
        if self._failure_count >= self.failure_threshold:
            if self._state != CircuitState.OPEN:
                logger.warning(
                    "[CircuitBreaker:%s] Opening circuit after %d failures",
                    self.name,
                    self._failure_count,
                )
            self._state = CircuitState.OPEN


class CircuitBreakerRegistry:
    """Manages circuit breakers keyed by provider name."""

    def __init__(
        self,
        default_failure_threshold: int = 3,
        default_recovery_timeout: float = 60.0,
    ):
        self._breakers: dict[str, CircuitBreaker] = {}
        self._default_failure_threshold = default_failure_threshold
        self._default_recovery_timeout = default_recovery_timeout

    def get(self, name: str) -> CircuitBreaker:
        if name not in self._breakers:
            self._breakers[name] = CircuitBreaker(
                failure_threshold=self._default_failure_threshold,
                recovery_timeout=self._default_recovery_timeout,
                name=name,
            )
        return self._breakers[name]
