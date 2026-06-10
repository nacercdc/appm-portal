"""
reporting/tasks.py
-------------------
Celery beat periodic tasks for KPI snapshot generation.

Scheduled in settings via CELERY_BEAT_SCHEDULE:
  - snapshot_global_kpis: daily at 02:00 UTC
  - snapshot_per_ms_kpis: weekly on Monday at 03:00 UTC

Usage (manual trigger):
  from reporting.tasks import snapshot_global_kpis
  snapshot_global_kpis.delay()
"""
from celery import shared_task
from django.utils import timezone


@shared_task(name="reporting.snapshot_global_kpis")
def snapshot_global_kpis():
    """Compute and store global (all-MS) KPI snapshots."""
    from reporting.kpis import snapshot_all
    period = timezone.now().strftime("%Y-%m")
    pks = snapshot_all(member_state=None, period_label=period)
    return {"period": period, "snapshots_created": len(pks)}


@shared_task(name="reporting.snapshot_per_ms_kpis")
def snapshot_per_ms_kpis():
    """Compute and store per-member-state KPI snapshots."""
    from members.models import MemberState
    from reporting.kpis import snapshot_all
    period = timezone.now().strftime("%Y-%m")
    total = 0
    for ms in MemberState.objects.filter(status="ACTIVE"):
        pks = snapshot_all(member_state=ms, period_label=period)
        total += len(pks)
    return {"period": period, "snapshots_created": total}
