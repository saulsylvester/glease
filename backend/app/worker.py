from __future__ import annotations

from datetime import datetime
from apscheduler.schedulers.blocking import BlockingScheduler

from .config import settings
from .db import session_scope
from .models import SourceConfig
from .services.sync import run_sync_for_source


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
        sources = db.query(SourceConfig).filter(SourceConfig.is_enabled == True).all()
        for source in sources:
            try:
                run_sync_for_source(db, source.source)
            except Exception:
                continue


if __name__ == "__main__":
    sync_all()
    bootstrap_scheduler()
