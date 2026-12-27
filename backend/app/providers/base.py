"""Typed provider interfaces, custom exceptions, and transient retry utilities."""

from __future__ import annotations

import asyncio
import random
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")

NON_RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({400, 402, 403, 422})


class ProviderError(Exception):
    """Base error for upstream AI providers."""


class QuotaExceeded402(ProviderError):
    """Raised on HTTP 402 insufficient_quota_error (never retry)."""


class RateLimit429(ProviderError):
    """Raised on HTTP 429 RESOURCE_EXHAUSTED (transient, eligible for failover/retry)."""


class ProviderTimeout(ProviderError):
    """Raised when an upstream call exceeds its asyncio.wait_for deadline."""


class BaseLLMProvider(ABC):
    """Abstract streaming LLM interface."""

    @abstractmethod
    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        system_prompt: str,
        model: str,
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        """Yield streamed text chunks from the LLM."""
        raise NotImplementedError
        yield ""  # pragma: no cover


async def retry_transient(
    fn: Callable[[], Awaitable[T]],
    max_retries: int = 1,
    base_delay_s: float = 0.25,
) -> T:
    """Retry only transient errors (429, timeouts, network) with exponential backoff + jitter.

    NEVER retries QuotaExceeded402 or non-retryable client errors.
    """
    last_exc: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return await fn()
        except QuotaExceeded402:
            raise
        except (RateLimit429, ProviderTimeout, asyncio.TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt >= max_retries:
                raise
            delay = base_delay_s * (2**attempt) + random.uniform(0.0, 0.15)
            await asyncio.sleep(delay)
    assert last_exc is not None
    raise last_exc
