from __future__ import annotations

from apscheduler.schedulers.blocking import BlockingScheduler

from knowledge_core.config import settings
from knowledge_core.db import session_scope
from knowledge_core.sync import list_enabled_sources, run_sync_for_source


def bootstrap_scheduler():
    sched = BlockingScheduler(daemon=True)
    sched.add_job(
        sync_all,
        "interval",
        hours=settings.sync_interval_hours,
        id="daily_sync",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=120,
    )
    sched.start()


def sync_all():
    with session_scope() as db:
        for source_name in list_enabled_sources(db):
            try:
                run_sync_for_source(db, source_name)
            except Exception:
                continue


if __name__ == "__main__":
    sync_all()
    bootstrap_scheduler()
