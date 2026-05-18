from __future__ import annotations

import asyncio
import logging

from app.services.java_crm_metadata_cache_service import JavaCrmMetadataCacheService

logger = logging.getLogger("intellisales.java_crm.metadata_scheduler")


class JavaCrmMetadataRefreshScheduler:
    """Periodic refresh scheduler for Java CRM metadata cache."""

    def __init__(
        self,
        metadata_service: JavaCrmMetadataCacheService,
        interval_seconds: int,
    ) -> None:
        self.metadata_service = metadata_service
        self.interval_seconds = max(60, interval_seconds)
        self._stop_event = asyncio.Event()
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run(), name="java-crm-metadata-refresh")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                result = await self.metadata_service.refresh_all()
                logger.info(
                    "metadata_refresh_success total_groups=%s refreshed_at=%s",
                    result.get("totalGroups"),
                    result.get("refreshedAt"),
                )
            except Exception as exc:  # pragma: no cover - background safety guard
                logger.warning("metadata_refresh_failed error=%s", exc)
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=self.interval_seconds)
            except asyncio.TimeoutError:
                continue
