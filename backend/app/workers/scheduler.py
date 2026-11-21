"""Background scheduler worker loop for RentMate.

Runs periodic reminder jobs in an asynchronous non-blocking background task.
Only starts when explicitly enabled by SCHEDULER_ENABLED configuration.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import uuid
from typing import Any

from app.core.config import settings
from app.services.scheduler_service import run_all_scheduled_jobs

logger = logging.getLogger("rentmate.scheduler.worker")


class BackgroundScheduler:
    """Manages periodic execution of RentMate scheduled jobs."""

    def __init__(self) -> None:
        self._task: asyncio.Task[Any] | None = None
        self._running: bool = False
        self._worker_id: str = f"worker-{uuid.uuid4().hex[:8]}"

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self) -> None:
        """Start the background scheduler task if enabled by settings."""
        if not settings.SCHEDULER_ENABLED:
            logger.info("Background scheduler is disabled (SCHEDULER_ENABLED=False).")
            return

        if self._running:
            logger.warning("Background scheduler is already running.")
            return

        self._running = True
        loop = asyncio.get_running_loop()
        self._task = loop.create_task(self._scheduler_loop())
        logger.info(
            "Background scheduler started with ID '%s' (interval=%ds).",
            self._worker_id,
            settings.SCHEDULER_INTERVAL_SECONDS,
        )

    async def stop(self) -> None:
        """Gracefully terminate the background scheduler task."""
        if not self._running:
            return

        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        self._task = None
        logger.info("Background scheduler stopped.")

    async def _scheduler_loop(self) -> None:
        """Periodic loop executing scheduled jobs in threadpool."""
        loop = asyncio.get_running_loop()

        while self._running:
            try:
                logger.debug("Scheduler running scheduled jobs tick...")
                # Run database queries in worker threadpool to avoid blocking event loop
                await loop.run_in_executor(
                    None,
                    run_all_scheduled_jobs,
                    None,
                    self._worker_id,
                )
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.exception("Unexpected error in scheduler loop: %s", exc)

            try:
                await asyncio.sleep(settings.SCHEDULER_INTERVAL_SECONDS)
            except asyncio.CancelledError:
                break


# Global scheduler instance for application lifespan integration
scheduler = BackgroundScheduler()
