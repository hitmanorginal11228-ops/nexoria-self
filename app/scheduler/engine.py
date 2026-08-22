"""
Scheduler Engine — wraps APScheduler's AsyncIOScheduler to run plugin
`run_once()` ticks on interval or cron triggers, backed by ScheduledTask
rows so schedules survive a restart.
"""
from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy import select

from app.core.logging import get_logger
from app.database.base import session_scope
from app.database.models import ScheduledTask
from app.modules.manager import module_manager
from app.utils.exceptions import PluginError

logger = get_logger(__name__)


class SchedulerEngine:
    def __init__(self) -> None:
        self._scheduler = AsyncIOScheduler()

    def start(self) -> None:
        self._scheduler.start()
        logger.info("Scheduler engine started")

    def shutdown(self) -> None:
        self._scheduler.shutdown(wait=False)
        logger.info("Scheduler engine stopped")

    def _job_id(self, task: ScheduledTask) -> str:
        return f"task:{task.id}"

    async def _run_task(self, account_id: str, plugin_slug: str, task_id: str) -> None:
        instance = module_manager.get_active(account_id, plugin_slug)
        if instance is None:
            logger.warning("Skipping task %s — plugin '%s' is not active for account %s", task_id, plugin_slug, account_id)
            return
        try:
            await instance.run_once()
        except Exception:
            logger.exception("Scheduled task %s failed", task_id)

        async with session_scope() as db:
            from datetime import datetime, timezone
            result = await db.execute(select(ScheduledTask).where(ScheduledTask.id == task_id))
            row = result.scalar_one_or_none()
            if row:
                row.last_run_at = datetime.now(timezone.utc)

    def schedule(self, task: ScheduledTask) -> None:
        if task.trigger_type == "interval":
            trigger = IntervalTrigger(seconds=int(task.trigger_value))
        elif task.trigger_type == "cron":
            trigger = CronTrigger.from_crontab(task.trigger_value)
        else:
            raise PluginError(f"Unknown trigger_type '{task.trigger_type}'")

        self._scheduler.add_job(
            self._run_task,
            trigger=trigger,
            id=self._job_id(task),
            replace_existing=True,
            args=[task.account_id, task.plugin_slug, task.id],
        )
        logger.info("Scheduled task '%s' (%s: %s)", task.name, task.trigger_type, task.trigger_value)

    def unschedule(self, task: ScheduledTask) -> None:
        job_id = self._job_id(task)
        if self._scheduler.get_job(job_id):
            self._scheduler.remove_job(job_id)
            logger.info("Unscheduled task '%s'", task.name)

    async def load_all_enabled(self) -> None:
        """Load every enabled ScheduledTask row into the live scheduler — call on startup."""
        async with session_scope() as db:
            result = await db.execute(select(ScheduledTask).where(ScheduledTask.is_enabled.is_(True)))
            tasks = list(result.scalars().all())
        for task in tasks:
            self.schedule(task)


scheduler_engine = SchedulerEngine()
