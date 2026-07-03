"""Small retry helper with exponential backoff.

Used to wrap transient LLM / embedding API calls. A job is only marked
FAILED after all retries are exhausted (see rfp_service).
"""
from __future__ import annotations

import logging
import time
from typing import Callable, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


def with_retries(
    fn: Callable[[], T],
    *,
    attempts: int = 5,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    label: str = "operation",
) -> T:
    """Run ``fn`` retrying on any exception with exponential backoff.

    Delays: base_delay, 2x, 4x ... capped at ``max_delay``.
    Re-raises the last exception if all attempts fail.
    """
    last_exc: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - transient API errors vary widely
            last_exc = exc
            if attempt == attempts:
                break
            delay = min(base_delay * (2 ** (attempt - 1)), max_delay)
            logger.warning(
                "%s failed (attempt %d/%d): %s — retrying in %.1fs",
                label, attempt, attempts, exc, delay,
            )
            time.sleep(delay)

    assert last_exc is not None
    logger.error("%s failed after %d attempts: %s", label, attempts, last_exc)
    raise last_exc
