"""Router endpoints for serialized export, history, and reporting data."""

from __future__ import annotations

import csv
import calendar
import io
import logging
from decimal import Decimal, InvalidOperation
from datetime import date, datetime, timedelta, timezone
from collections import defaultdict
from typing import Annotated, Optional

from fastapi import Depends, HTTPException, Path, Query
from fastapi.responses import Response
from psycopg2.extensions import connection as PGConnection
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, legal
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak, Paragraph, SimpleDocTemplate,
    Spacer, Table, TableStyle
)

from app.database.grabbers import (
    add_total_estimate_project,
    grab_history_rows,
    get_project_link, get_project_links,
    get_project_assignees,
    get_project_start_dates,
    get_project_task_counts,
    get_completed_leaf_task_weight_rows,
    get_first_project_sync_time,
    get_project_config_additions_between_dates,
    get_sync_times, get_task_additions_between_dates,
    get_task_list_rows,
    get_task_predecessors,
    get_total_estimate_project_ids,
    remove_total_estimate_project,
    get_task_count_history,
    get_latest_project_average_duration,
    update_project_go_live_date,
)
from app.database.setup import get_connection
from app.connectors.jira import MockJira
from app.schemas.serializers import (
    DailyAveragesResponse,
    DailyDurationAveragesResponse,
    HistogramConfigureResponse,
    OverviewListResponse,
    ProjectHistoryResponse, TaskListResponse,
    AssigneeTaskMetrics,
    DailyTaskHistoryResponse,
    DaysLeftEntry,
    TotalEstimateProjectListResponse,
    ProjectTaskWeightResponse,
    UpdateGoLiveRequest,
    UpdateGoLiveResponse,
)
from app.utils.auth import get_current_user, require_admin
from app.utils.exports import (
    CHART_EXPORT_FIELDS, CHART_EXPORT_HEADERS,
    TASK_EXPORT_FIELDS, TASK_EXPORT_HEADERS,
    DrawingFlowable, _format_seconds,
    build_avg_completion_line_drawing,
    build_avg_completion_series,
    build_project_timeline_bar_drawing
)
from app.utils.project_trends import (
    get_daily_task_blocked,
    get_daily_task_completions,
    get_project_history,
    local_sync_date, local_sync_hour, REPORT_TIMEZONE,
)
from app.utils.router_errors import HandledAPIRouter

log = logging.getLogger(__name__)
DEFAULT_TASK_STORY_POINTS = 3
DEFAULT_TASK_DURATION = "2d"
router = HandledAPIRouter(
    prefix="/serialized",
    tags=["Serialized"],
)


def _tasks_added_by_project(
    by_project, task_rows, window_start, window_end
):
    """Return in-window task additions by project with exact timestamps."""
    task_ids_by_project = {project_id: [] for project_id in by_project}
    task_additions_by_project = {project_id: [] for project_id in by_project}
    first_sync_by_project = {
        project_id: project_rows[0]["sync_time"]
        for project_id, project_rows in by_project.items()
        if project_rows
    }
    for row in task_rows:
        project_id = row["project_id"]
        first_sync = first_sync_by_project.get(project_id)
        first_seen_at = _report_datetime(row["first_seen_at"])
        if (
            first_sync is None
            or first_seen_at <= _report_datetime(first_sync)
            or first_seen_at < _report_datetime(window_start)
            or first_seen_at >= _report_datetime(window_end)
        ):
            continue
        task_id = int(row["task_id"])
        timestamp = first_seen_at.isoformat()
        task_ids_by_project.setdefault(project_id, []).append(task_id)
        task_additions_by_project.setdefault(project_id, []).append({
            "timestamp": timestamp,
            "task_id": task_id,
            "task_name": row["task_name"],
        })

    additions = []
    for project_id, project_rows in by_project.items():
        task_ids = task_ids_by_project.get(project_id, [])
        additions.append({
            "project_id": project_id,
            "tasks": len(task_ids),
            "task_ids": task_ids,
            "task_additions": task_additions_by_project.get(project_id, []),
        })
    return additions


def _report_datetime(value):
    """Normalize a timestamp to the reporting timezone."""
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        value = value.replace(tzinfo=REPORT_TIMEZONE)
    return value.astimezone(REPORT_TIMEZONE)


def _sync_before_bucket_end(value, boundary, is_hourly):
    """Return whether a sync belongs before an exclusive bucket end."""
    timestamp = (
        local_sync_hour(value)
        if is_hourly
        else _report_datetime(value)
    )
    return timestamp < boundary


def _project_report_window(range_key, now):
    """Return the bucket configuration shared by project chart ranges."""
    today = now.date()
    if range_key == "1D":
        first_bucket = now.replace(minute=0, second=0, microsecond=0) - timedelta(
            hours=23
        )
        return True, 24, first_bucket, today

    if range_key == "5D":
        first_date = today - timedelta(days=4)
    elif range_key in {"1M", "6M"}:
        months = 1 if range_key == "1M" else 6
        month = today.month - months
        year = today.year
        while month <= 0:
            year -= 1
            month += 12
        first_date = today.replace(
            year=year,
            month=month,
            day=min(today.day, calendar.monthrange(year, month)[1]),
        )
    else:  # YTD
        first_date = today.replace(month=1, day=1)

    first_bucket = datetime.combine(
        first_date, datetime.min.time(), tzinfo=now.tzinfo
    )
    return False, (today - first_date).days + 1, first_bucket, today


def get_db():
    """Yield a database connection and close it after use."""
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


def time_until_next_sync(times, now):
    """Return the next sync interval in seconds, handling midnight rollover."""
    if not times:
        return None

    candidates = [
        datetime.combine(now.date() + timedelta(days=offset), t)
        for t in times
        for offset in (0, 1)
    ]
    future_times = [dt for dt in candidates if dt >= now]
    next_time = min(future_times) if future_times else min(candidates)
    return int((next_time - now).total_seconds())


def to_local_time(value):
    """Convert a timestamp-like value into a localized display string."""
    if not value:
        return None

    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return value

    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone().strftime("%Y-%m-%d %I:%M:%S %p")

    return value


def _sync_times_by_project(rows):
    """Group configured sync times by project ID."""
    grouped = {}
    for row in rows:
        times = [
            value
            for value in (row["sync_time_one"], row["sync_time_two"])
            if value
        ]
        if times:
            grouped.setdefault(row["sync_project_id"], []).extend(
                times
            )
    return grouped


def _overview_row(project, sync_times, project_by_id, now):
    """Build one overview response row."""
    project_id = int(project["project_id"])
    current = project["current_total_progress"]
    previous = project["last_total_progress"]
    changed = current - previous if current is not None and previous is not None else None
    project_data = project_by_id.get(project_id)
    return {
        "id": project["id"],
        "project_id": project["project_id"],
        "project_name": project_data["name"] if project_data else None,
        "jira_project_key": project["jira_project_key"],
        "current_progress": current,
        "changed_since_last_sync": changed,
        "last_synced": to_local_time(project["last_synced"]),
        "time_until_next_sync": time_until_next_sync(
            sync_times.get(project_id, []), now
        ),
    }


# =====Endpoints=====#


def _build_overview_list_response(
    db: PGConnection,
) -> OverviewListResponse:
    """Query and assemble the overview response payload."""
    projects = get_project_links(db)
    sync_rows = get_sync_times(db)

    sync_times_by_project = _sync_times_by_project(sync_rows)
    now = datetime.now()

    projects_by_id = {int(project["id"]): project for project in MockJira().projects()}
    assignees = get_project_assignees(db)
    start_dates = get_project_start_dates(db)
    results = []
    for project in projects:
        project_id = int(project["project_id"])
        counts = get_project_task_counts(db, project_id)
        health = None
        if counts["total"]:
            if counts["open"] > counts["completed"]:
                health = "red"
            elif counts["blocked"]:
                health = "yellow"
            else:
                health = "green"
        results.append({
            **_overview_row(project, sync_times_by_project, projects_by_id, now),
            "assignees": assignees.get(project_id, []),
            "project_start_date": start_dates.get(project_id),
            "go_live_date": project["go_live_date"],
            "project_health": health,
        })

    return OverviewListResponse(
        configured_projects=results, number_of_projects=len(results)
    )


@router.get(
    "/overview/all",
    response_model=OverviewListResponse,
)
def get_project_overview(
    _: dict = Depends(get_current_user),
    db: PGConnection = Depends(get_db),
):
    """Return sync status for all configured mock Jira projects."""
    return _build_overview_list_response(db)


@router.get(
    "/project-history/{project_id}",
    response_model=ProjectHistoryResponse,
)
def get_formatted_project_history(
    project_id: int,
    range_key: str = Query(
        ..., alias="range", pattern=r"^(1D|5D|1M|6M|YTD)$"
    ),
    _: dict = Depends(get_current_user),
    db: PGConnection = Depends(get_db),
):
    """Return chart-formatted hourly or daily history for one project."""
    now = datetime.now(REPORT_TIMEZONE)
    is_hourly, _, first_bucket, today = _project_report_window(
        range_key, now
    )
    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT percent_complete, average_duration,
                   last_percent_complete, last_average_duration, sync_time
            FROM history
            WHERE project_id = %s
            ORDER BY sync_time, id;
            """,
            (project_id,),
        )
        history_rows = cursor.fetchall()

    def row_value(row, name, index):
        return row[name] if isinstance(row, dict) else row[index]

    rows = [
        {
            "percent_complete": row_value(row, "percent_complete", 0),
            "average_duration": row_value(row, "average_duration", 1),
            "last_percent_complete": row_value(row, "last_percent_complete", 2),
            "last_average_duration": row_value(row, "last_average_duration", 3),
            "sync_time": row_value(row, "sync_time", 4),
        }
        for row in history_rows
    ]

    def duration_in_days(value):
        if value in (None, ""):
            return None
        try:
            return float(str(value).strip().removesuffix("d").strip())
        except (TypeError, ValueError):
            return None

    current_bucket = now.replace(minute=0, second=0, microsecond=0)
    window_end = (
        current_bucket + timedelta(hours=1)
        if is_hourly
        else first_bucket + timedelta(
            days=(today - first_bucket.date()).days + 1
        )
    )
    task_additions_window_end = now if is_hourly else window_end
    history = []
    for offset in range(24 if is_hourly else (today - first_bucket.date()).days + 1):
        bucket = first_bucket + (
            timedelta(hours=offset)
            if is_hourly
            else timedelta(days=offset)
        )
        boundary = bucket + (
            timedelta(hours=1)
            if is_hourly
            else timedelta(days=1)
        )
        eligible = [
            row for row in rows
            if _sync_before_bucket_end(
                row["sync_time"], boundary, is_hourly
            )
        ]
        if not eligible:
            continue
        latest = eligible[-1]
        duration = next(
            (
                duration_in_days(row["average_duration"])
                for row in reversed(eligible)
                if duration_in_days(row["average_duration"]) is not None
            ),
            None,
        )
        progress = float(latest["percent_complete"])
        last_progress = latest["last_percent_complete"]
        last_duration = duration_in_days(
            latest["last_average_duration"]
        )
        latest_bucket = (
            local_sync_hour(latest["sync_time"])
            if is_hourly
            else local_sync_date(latest["sync_time"])
        )
        bucket_value = bucket if is_hourly else bucket.date()
        is_new_value = latest_bucket == bucket_value
        history.append({
            "timestamp" if is_hourly else "date": (
                bucket.isoformat() if is_hourly else bucket.date().isoformat()
            ),
            "percent_complete": progress,
            "average_duration": duration,
            "last_percent_complete": last_progress,
            "last_average_duration": last_duration,
            "changed_percent_complete": (
                None
                if not is_new_value
                or last_progress is None
                or progress == last_progress
                else progress - last_progress
            ),
            "changed_average_duration": (
                None
                if not is_new_value
                or duration is None
                or last_duration is None
                or duration == last_duration
                else duration - last_duration
            ),
        })

    task_addition_rows = get_task_additions_between_dates(
        db,
        [project_id],
        first_bucket.date(),
        today,
    )
    first_sync = get_first_project_sync_time(db, project_id)
    task_addition_rows = [
        row for row in task_addition_rows
        if first_sync is not None
        and _report_datetime(row["first_seen_at"])
        > _report_datetime(first_sync)
        and (
            not is_hourly
            or first_bucket
            <= _report_datetime(row["first_seen_at"])
            < task_additions_window_end
        )
    ]
    has_comparable_sync = len(rows) > 1
    task_ids_by_bucket = {}
    task_additions_by_bucket = {}
    for row in task_addition_rows:
        task_bucket_key = _report_datetime(row["first_seen_at"]).isoformat()
        task_id = int(row["task_id"])
        task_ids_by_bucket.setdefault(task_bucket_key, []).append(task_id)
        task_additions_by_bucket.setdefault(task_bucket_key, []).append({
            "timestamp": task_bucket_key,
            "task_id": task_id,
            "task_name": row["task_name"],
        })

    empty_bucket = current_bucket.isoformat()
    if not task_ids_by_bucket:
        task_ids_by_bucket[empty_bucket] = []

    return ProjectHistoryResponse(
        range=range_key,
        unit="days",
        history=history,
        tasks_added=[
            {
                "timestamp": bucket,
                "tasks": (
                    len(task_ids)
                    if has_comparable_sync
                    else None
                ),
                "task_ids": (
                    task_ids if has_comparable_sync else []
                ),
                "task_additions": (
                    task_additions_by_bucket.get(bucket, [])
                    if has_comparable_sync
                    else []
                ),
            }
            for bucket, task_ids in task_ids_by_bucket.items()
        ],
    )


@router.get(
    "/project-history/{project_id}/completion-history",
    response_model=DailyTaskHistoryResponse,
)
def get_project_completion_history(
    project_id: int,
    amt_of_days_before_today: int,
    _: dict = Depends(get_current_user),
    db: PGConnection = Depends(get_db),
):
    """Return daily task completion counts for a project."""
    return DailyTaskHistoryResponse(
        daily_counts=get_daily_task_completions(
            project_id,
            db,
            days_back=amt_of_days_before_today,
        )
    )


@router.get(
    "/project-history/{project_id}/blocked-history",
    response_model=DailyTaskHistoryResponse,
)
def get_project_blocked_history(
    project_id: int,
    amt_of_days_before_today: int,
    _: dict = Depends(get_current_user),
    db: PGConnection = Depends(get_db),
):
    """Return daily blocked-task counts for a project."""
    return DailyTaskHistoryResponse(
        daily_counts=get_daily_task_blocked(
            project_id,
            db,
            days_back=amt_of_days_before_today,
        )
    )


@router.get(
    "/chart-data/overall-average-percent-complete",
    response_model=DailyAveragesResponse,
)
def get_total_estimate_list_progress_averages(
    range_key: str = Query(
        ..., alias="range", pattern=r"^(1D|5D|1M|6M|YTD)$"
    ),
    _: dict = Depends(get_current_user),
    db: PGConnection = Depends(get_db),
):
    """Return carry-forward progress history for tracked projects."""
    rows = get_total_estimate_project_ids(db)
    now = datetime.now(REPORT_TIMEZONE)
    today = now.date()
    is_hourly = range_key == "1D"
    if is_hourly:
        bucket_count = 24
        first_bucket = (
            now.replace(minute=0, second=0, microsecond=0)
            - timedelta(hours=23)
        )
    else:
        if range_key == "5D":
            first_date = today - timedelta(days=4)
        elif range_key in {"1M", "6M"}:
            months = 1 if range_key == "1M" else 6
            month = today.month - months
            year = today.year
            while month <= 0:
                year -= 1
                month += 12
            first_date = today.replace(
                year=year,
                month=month,
                day=min(today.day, calendar.monthrange(year, month)[1]),
            )
        else:
            first_date = today.replace(month=1, day=1)
        bucket_count = (today - first_date).days + 1
        first_bucket = datetime.combine(
            first_date, datetime.min.time(), tzinfo=now.tzinfo
        )
    window_start_date = first_bucket.date()

    project_ids = [row["project_id"] for row in rows]
    raw_rows = grab_history_rows(db, project_ids)

    history_rows = [
        {
            "project_id": row["project_id"] if isinstance(row, dict) else row[0],
            "value": row["percent_complete"] if isinstance(row, dict) else row[1],
            "tasks_added": row["tasks_added"] if isinstance(row, dict) else row[2],
            "sync_time": row["sync_time"] if isinstance(row, dict) else row[3],
        }
        for row in raw_rows
    ]
    by_project = {project_id: [] for project_id in project_ids}
    for row in history_rows:
        by_project.setdefault(row["project_id"], []).append(row)

    task_addition_rows = get_task_additions_between_dates(
        db, project_ids, window_start_date, today
    )
    tasks_added_by_project = _tasks_added_by_project(
        by_project, task_addition_rows, first_bucket, now
    )

    history = []
    scope_changes = []
    populated_projects = [project_rows for project_rows in by_project.values() if project_rows]
    only_first_syncs = bool(populated_projects) and all(
        len(project_rows) == 1 for project_rows in populated_projects
    )
    for offset in range(bucket_count):
        bucket = first_bucket + (
            timedelta(hours=offset)
            if is_hourly
            else timedelta(days=offset)
        )
        boundary = bucket + (
            timedelta(hours=1)
            if is_hourly
            else timedelta(days=1)
        )
        values = []
        added = 0
        for project_rows in by_project.values():
            comparable_rows = project_rows[1:]
            eligible = [
                row for row in comparable_rows
                if _sync_before_bucket_end(
                    row["sync_time"], boundary, is_hourly
                )
            ]
            if eligible:
                values.append(float(eligible[-1]["value"]))
            if not is_hourly:
                added += sum(
                    int(row["tasks_added"] or 0)
                    for row in comparable_rows
                    if local_sync_date(row["sync_time"]) == bucket.date()
                )
        if not values:
            if (
                not is_hourly
                and only_first_syncs
                and any(
                    project_rows
                    and local_sync_date(project_rows[0]["sync_time"]) == bucket.date()
                    for project_rows in by_project.values()
                )
            ):
                scope_changes.append({
                    "date": bucket.date().isoformat(),
                    "tasks_added": None,
                })
            continue
        point = {
            "timestamp" if is_hourly else "date":
                bucket.isoformat() if is_hourly else bucket.date().isoformat(),
            "average_progress": sum(values) / len(values),
        }
        if not is_hourly:
            point["project_count"] = len(values)
            if added:
                scope_changes.append({
                    "date": bucket.date().isoformat(),
                    "tasks_added": added,
                })
        history.append(point)

    current = history[-1]["average_progress"] if history else None
    previous = history[-2]["average_progress"] if len(history) > 1 else current
    return DailyAveragesResponse(
        range=range_key,
        unit="days",
        aggregation="mean_of_project_averages",
        summary={
            "current": current,
            "previous": previous,
            "change": None if current is None or previous is None else current - previous,
            "high": max((point["average_progress"] for point in history), default=None),
            "low": min((point["average_progress"] for point in history), default=None),
            "project_count": history[-1].get("project_count", len(values)) if history else 0,
        },
        history=history,
        scope_changes=scope_changes,
        projects_added=get_project_config_additions_between_dates(
            db, window_start_date, today
        ),
        tasks_added=tasks_added_by_project,
    )


@router.get(
    "/chart-data/overall-average-duration",
    response_model=DailyDurationAveragesResponse,
)
def get_total_estimate_list_duration_averages(
    range_key: str = Query(
        ..., alias="range", pattern=r"^(1D|5D|1M|6M|YTD)$"
    ),
    _: dict = Depends(get_current_user),
    db: PGConnection = Depends(get_db),
):
    """Return carry-forward average-duration history for tracked projects."""
    rows = get_total_estimate_project_ids(db)
    now = datetime.now(REPORT_TIMEZONE)
    today = now.date()
    is_hourly = range_key == "1D"
    if is_hourly:
        bucket_count = 24
        first_bucket = (
            now.replace(minute=0, second=0, microsecond=0)
            - timedelta(hours=23)
        )
    else:
        if range_key == "5D":
            first_date = today - timedelta(days=4)
        elif range_key in {"1M", "6M"}:
            months = 1 if range_key == "1M" else 6
            month = today.month - months
            year = today.year
            while month <= 0:
                year -= 1
                month += 12
            # Clamp to the final day of the target month.
            first_date = today.replace(
                year=year,
                month=month,
                day=min(today.day, calendar.monthrange(year, month)[1]),
            )
        else:  # YTD
            first_date = today.replace(month=1, day=1)
        bucket_count = (today - first_date).days + 1
        first_bucket = datetime.combine(
            first_date, datetime.min.time(),
            tzinfo=now.tzinfo,
        )
    window_start_date = first_bucket.date()
    project_ids = [row["project_id"] for row in rows]
    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT project_id, average_duration,
                   snapshot_counts->>'tasks_added' AS tasks_added,
                   sync_time
            FROM history
            WHERE project_id = ANY(%s)
            ORDER BY project_id, sync_time, id
            """,
            (project_ids or [0],),
        )
        raw_history_rows = cursor.fetchall()
        history_rows = [
            {
                "project_id": (
                    row["project_id"]
                    if isinstance(row, dict)
                    else row[0]
                ),
                "average_duration": (
                    row["average_duration"] if isinstance(row, dict) else row[1]
                ),
                "tasks_added": (
                    row["tasks_added"] if isinstance(row, dict) else row[2]
                ),
                "sync_time": (
                    row["sync_time"] if isinstance(row, dict) else row[3]
                ),
            }
            for row in raw_history_rows
        ]

    by_project = {project_id: [] for project_id in project_ids}
    for row in history_rows:
        by_project.setdefault(row["project_id"], []).append(row)

    task_addition_rows = get_task_additions_between_dates(
        db, project_ids, window_start_date, today
    )
    tasks_added_by_project = _tasks_added_by_project(
        by_project, task_addition_rows, first_bucket, now
    )

    def duration_days(value):
        if value in (None, ""):
            return None
        try:
            return float(str(value).strip().removesuffix("d").strip())
        except (TypeError, ValueError):
            return None

    history = []
    scope_changes = []
    populated_projects = [rows for rows in by_project.values() if rows]
    only_first_syncs = bool(populated_projects) and all(
        len(rows) == 1 for rows in populated_projects
    )
    for offset in range(bucket_count):
        bucket = first_bucket + (
            timedelta(hours=offset)
            if is_hourly
            else timedelta(days=offset)
        )
        boundary = bucket + (
            timedelta(hours=1)
            if is_hourly
            else timedelta(days=1)
        )
        values = []
        added = 0
        for project_rows in by_project.values():
            # The first sync establishes the baseline; it is not a change
            # and must not make a one-sync project look comparable.
            comparable_rows = project_rows[1:]
            eligible = [
                r for r in comparable_rows
                if _sync_before_bucket_end(
                    r["sync_time"], boundary, is_hourly
                )
            ]
            if eligible:
                value = next(
                    (
                        duration_days(row["average_duration"])
                        for row in reversed(eligible)
                        if duration_days(row["average_duration"]) is not None
                    ),
                    None,
                )
                if value is not None:
                    values.append(value)
            if not is_hourly:
                added += sum(
                    int(r["tasks_added"] or 0) for r in comparable_rows
                    if local_sync_date(r["sync_time"]) == bucket.date()
                )
        if not values:
            if (
                not is_hourly
                and only_first_syncs
                and any(
                    rows
                    and local_sync_date(rows[0]["sync_time"]) == bucket.date()
                    for rows in by_project.values()
                )
            ):
                scope_changes.append({
                    "date": bucket.date().isoformat(),
                    "tasks_added": None,
                })
            continue
        average = sum(values) / len(values)
        point = {
            "timestamp" if is_hourly else "date":
                bucket.isoformat() if is_hourly else bucket.date().isoformat(),
            "average_duration": average,
        }
        if not is_hourly:
            point["project_count"] = len(values)
            if added:
                scope_changes.append({
                    "date": bucket.date().isoformat(),
                    "tasks_added": added,
                })
        history.append(point)

    current = history[-1]["average_duration"] if history else None
    prior = history[-2]["average_duration"] if len(history) > 1 else current
    summary = {
        "current": current,
        "previous": prior,
        "change": None if current is None or prior is None else current - prior,
        "high": max((p["average_duration"] for p in history), default=None),
        "low": min((p["average_duration"] for p in history), default=None),
        "project_count": (
            history[-1].get("project_count", len(values))
            if history else 0
        ),
    }
    return DailyDurationAveragesResponse(
        range=range_key,
        unit="days",
        aggregation="mean_of_project_averages",
        summary=summary,
        history=history,
        scope_changes=scope_changes,
        projects_added=get_project_config_additions_between_dates(
            db, window_start_date, today
        ),
        tasks_added=tasks_added_by_project,
    )


@router.get(
    "/histogram/total_estimate_list",
    response_model=TotalEstimateProjectListResponse,
)
def get_total_estimate_list(
    _: dict = Depends(get_current_user),
    db: PGConnection = Depends(get_db),
):
    """Return the project IDs tracked in ``total_project_estimate_list``."""
    rows = get_total_estimate_project_ids(db)
    project_ids = [row["project_id"] for row in rows]
    return TotalEstimateProjectListResponse(
        project_ids=project_ids
    )


@router.post(
    "/histogram/total_estimate_list/{project_id}/add",
    response_model=HistogramConfigureResponse,
)
def add_total_estimate_list(
    project_id: int,
    _: dict = Depends(require_admin),
    db: PGConnection = Depends(get_db),
):
    """Add a project to ``total_project_estimate_list``."""
    existing_entry = get_project_link(db, project_id)
    if not existing_entry:
        raise HTTPException(
            status_code=404,
            detail=(
                "No project link found for project ID "
                f"{project_id}."
            ),
        )
    total_estimate_id = existing_entry["total_estimate_id"]
    if total_estimate_id is None:
        raise HTTPException(
            status_code=400,
            detail=(
                "Project link for project ID "
                f"{project_id} does not have "
                "a total_estimate_id."
            ),
        )

    add_total_estimate_project(db, project_id, total_estimate_id)
    return HistogramConfigureResponse(detail="Entry added successfully.")


@router.delete(
    "/histogram/total_estimate_list/{project_id}/remove",
    response_model=HistogramConfigureResponse,
)
def remove_total_estimate_list(
    project_id: int,
    _: dict = Depends(require_admin),
    db: PGConnection = Depends(get_db),
):
    """Remove a project from ``total_project_estimate_list``."""
    remove_total_estimate_project(db, project_id)
    return HistogramConfigureResponse(detail="Entry removed successfully.")


def _normalize_progress(value):
    if value is None:
        return None
    try:
        progress = float(value)
    except (TypeError, ValueError):
        return None
    return round(progress * 100 if progress <= 1 else progress, 2)


_INACTIVE_TASK_STATUSES = {"not doing", "cancelled", "canceled"}
_COMPLETED_TASK_STATUSES = {"completed", "done", "closed", "deployed"}
_NOT_STARTED_TASK_STATUSES = {"not started", "to do", "open"}
_OPEN_TASK_STATUSES = {"open", "not started", "to do"}
_IN_PROGRESS_TASK_STATUSES = {
    "dev in progress",
    "uat testing",
    "in progress",
}
_BLOCKED_TASK_STATUSES = {
    "blocked",
    "backlogged",
    "on hold",
    "paused",
    "idle",
}
_EXCLUDED_TASK_STATUSES = {
    "inactive",
    "not doing",
    "canceled",
    "cancelled",
}


def _universal_task_status(status):
    """Map a task status to one cumulative status category."""
    normalized = str(status or "").strip().casefold()
    if normalized in _COMPLETED_TASK_STATUSES:
        return "completed"
    if normalized in _IN_PROGRESS_TASK_STATUSES:
        return "in_progress"
    if normalized in _BLOCKED_TASK_STATUSES:
        return "blocked"
    if normalized in _OPEN_TASK_STATUSES:
        return "open"
    if normalized in _INACTIVE_TASK_STATUSES or normalized == "inactive":
        return "cancelled"
    if normalized in _EXCLUDED_TASK_STATUSES:
        return "excluded"
    return None


def _task_node(row):
    """Convert a database row into a hierarchy node."""
    return {
        "task_id": row["task_id"],
        "jira_issue_id": str(row["jira_issue_id"]),
        "issue_key": row.get("issue_key"),
        "issue_type": row.get("issue_type"),
        "parent_issue_id": str(row["parent_issue_id"]) if row["parent_issue_id"] else None,
        "task_name": row["name"],
        "task_status": row["status"],
        "task_priority": row["priority"],
        "assignee": row.get("assignee_name"),
        "assignee_email": row.get("assignee_email"),
        "team": row.get("team"),
        "start_date": row.get("start_date"),
        "end_date": row.get("end_date"),
        "duration": row.get("timeestimate"),
        "actual_start": row.get("actual_start"),
        "actual_duration": row.get("actual_duration"),
        "actual_end": row.get("actual_end"),
        "planned_start": row.get("planned_start"),
        "planned_duration": row.get("planned_duration"),
        "planned_end": row.get("planned_end"),
        "baseline_start": row.get("baseline_start"),
        "baseline_end": row.get("baseline_end"),
        "story_points": row.get("story_points"),
        "progress": _normalize_progress(row["percentage_complete"]),
        "last_progress": _normalize_progress(
            row.get("last_percentage_complete")
        ),
        "progress_change": None,
        "has_children": bool(row["has_children"]),
        "has_not_doing_parent": bool(row["has_not_doing_parent"]),
        "children": [],
        "predecessors": row.get("predecessors", []),
    }


def _apply_status_progress(node, inherited_status=None):
    status = str(node.get("task_status") or "").strip().casefold()
    if (
        inherited_status == "inactive"
        or node.get("has_not_doing_parent")
        or status in _INACTIVE_TASK_STATUSES
    ):
        effective_status = "inactive"
    elif (
        inherited_status == "completed"
        or status in _COMPLETED_TASK_STATUSES
    ):
        effective_status = "completed"
    else:
        effective_status = None

    node["_count_status"] = (
        effective_status if effective_status else status
    )

    for child in node["children"]:
        _apply_status_progress(child, effective_status)

    if effective_status == "inactive":
        node["progress"] = None
    elif effective_status == "completed":
        node["progress"] = 100.0
    elif status in _NOT_STARTED_TASK_STATUSES:
        node["progress"] = 0.0
    if node.get("progress") is not None and node.get("last_progress") is not None:
        node["progress_change"] = round(
            node["progress"] - node["last_progress"], 2
        )


def _roll_up_progress(node):
    child_progress = []
    child_last = []
    for child in node["children"]:
        _roll_up_progress(child)
        if child["progress"] is not None:
            child_progress.append(child["progress"])
        if child["last_progress"] is not None:
            child_last.append(child["last_progress"])
    if child_progress:
        node["progress"] = round(sum(child_progress) / len(child_progress), 2)
    if child_last:
        node["last_progress"] = round(sum(child_last) / len(child_last), 2)
    if node.get("progress") is not None and node.get("last_progress") is not None:
        node["progress_change"] = round(
            node["progress"] - node["last_progress"], 2
        )


def _flatten_task_nodes(nodes, prefix=""):
    flattened = []
    for index, node in enumerate(nodes, start=1):
        path = f"{prefix}{index}" if prefix else str(index)
        node["path"] = path
        node["indent_level"] = path.count(".")
        node["has_children"] = bool(node["children"])
        flattened.append({k: v for k, v in node.items() if k != "children"})
        if node["children"]:
            flattened.extend(_flatten_task_nodes(node["children"], f"{path}."))
    return flattened


def _build_task_hierarchy(rows):
    nodes = [_task_node(row) for row in rows]
    lookup = {node["jira_issue_id"]: node for node in nodes}
    roots = []
    for node in nodes:
        parent = lookup.get(node["parent_issue_id"])
        if parent:
            parent["children"].append(node)
        else:
            roots.append(node)
    for root in roots:
        _apply_status_progress(root)
        _roll_up_progress(root)
    return _flatten_task_nodes(roots)


def _parse_task_date(value):
    """Parse a task date value without failing the response."""
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _task_days_left(task, today):
    """Return baseline schedule status entries for a parent task."""
    entries = []
    baseline_start = _parse_task_date(task.get("baseline_start"))
    baseline_end = _parse_task_date(task.get("baseline_end"))
    actual_start = _parse_task_date(task.get("actual_start"))
    actual_end = _parse_task_date(task.get("actual_end"))
    planned_end = _parse_task_date(task.get("planned_end"))
    is_finished = (
        _universal_task_status(
            task.get("_count_status") or task.get("task_status")
        ) == "completed"
    )

    if is_finished:
        if actual_end and baseline_end:
            late_days = max((actual_end - baseline_end).days, 0)
            entries.append({
                "status": "finished_late" if late_days else "finished",
                "days": late_days,
            })
        else:
            entries.append({"status": "finished", "days": None})
    elif baseline_end:
        days_until_baseline_end = (baseline_end - today).days
        if days_until_baseline_end >= 0:
            forecast_late = planned_end and planned_end > baseline_end
            entries.append({
                "status": "at_risk" if forecast_late else "on_track",
                "days": days_until_baseline_end,
            })
        else:
            entries.append({
                "status": "overdue",
                "days": (today - baseline_end).days,
            })
    else:
        entries.append({"status": "on_track", "days": None})

    if actual_start and baseline_start:
        started_late_days = max((actual_start - baseline_start).days, 0)
        if started_late_days:
            entries.append({
                "status": "started_late",
                "days": started_late_days,
            })

    return [DaysLeftEntry(**entry) for entry in entries]


def _build_task_list_response(
    project_id: int,
    db: PGConnection,
):
    """Return the task hierarchy and counts for a specific project."""
    task_rows = get_task_list_rows(db, project_id)

    predecessors_by_task_id = defaultdict(list)
    for row in get_task_predecessors(db, project_id):
        predecessors_by_task_id[row["task_mapping_id"]].append({
            "predecessor_task_mapping_id": row["predecessor_task_mapping_id"],
            "task_id": row["task_id"],
            "name": row["name"],
            "dependency_type": row["dependency_type"],
            "lag": row["lag"],
        })

    tasks = _build_task_hierarchy([
        {**row, "predecessors": predecessors_by_task_id.get(row["id"], [])}
        for row in task_rows
    ])

    # Use leaf tasks for all counts; keep parents in the returned hierarchy.
    counted_tasks = [task for task in tasks if not task.get("has_children")]

    normalized_statuses = [
        _universal_task_status(
            str(task.get("_count_status") or task.get("task_status") or "")
            .strip()
            .casefold()
        )
        for task in counted_tasks
    ]

    number_of_tasks = sum(
        status not in {"excluded", "cancelled", None}
        for status in normalized_statuses
    )

    today = datetime.now(REPORT_TIMEZONE).date()
    for task in tasks:
        task["days_left"] = (
            _task_days_left(task, today)
            if task.get("has_children") else []
        )

    assignee_metrics = {}
    for task in counted_tasks:
        status = _universal_task_status(
            task.get("_count_status") or task.get("task_status")
        )
        assignee = task.get("assignee") or "Unassigned"

        if status in {None, "excluded", "cancelled"}:
            continue

        metrics = assignee_metrics.setdefault(
            assignee,
            {
                "completed_tasks": 0,
                "in_progress_tasks": 0,
                "blocked_tasks": 0,
                "open_tasks": 0,
            },
        )
        metrics[f"{status}_tasks"] += 1

    for task in tasks:
        effective_status = task.pop("_count_status", task.get("task_status"))
        task["task_status"] = _universal_task_status(effective_status)

    history_rows = get_task_count_history(db, project_id)
    average_duration_value = get_latest_project_average_duration(
        db, project_id
    )
    try:
        average_duration = float(
            str(average_duration_value).strip().removesuffix("d").strip()
        )
    except (TypeError, ValueError):
        average_duration = None

    count_history = []
    for row in history_rows:
        snapshot_counts = row["snapshot_counts"] or {}
        count_history.append({
            "captured_at": row["sync_time"],
            "tasks_added": (
                snapshot_counts.get("tasks_added")
                if snapshot_counts else None
            ),
            "completed_tasks": (
                snapshot_counts.get("completed_tasks")
                if snapshot_counts else None
            ),
            "total_tasks": (
                snapshot_counts.get("total_tasks")
                if snapshot_counts else None
            ),
        })

    return TaskListResponse(
        tasks=tasks,
        number_of_tasks=number_of_tasks,
        completed_task_count=sum(
            status == "completed" for status in normalized_statuses
        ),
        remaining_tasks_count=sum(
            status in {"open", "in_progress", "blocked"}
            for status in normalized_statuses
        ),
        in_progress_tasks_count=sum(
            status == "in_progress" for status in normalized_statuses
        ),
        open_tasks_count=sum(
            status == "open" for status in normalized_statuses
        ),
        blocked_task_count=sum(
            status == "blocked" for status in normalized_statuses
        ),
        assignee_metrics={
            assignee: AssigneeTaskMetrics(**metrics)
            for assignee, metrics in assignee_metrics.items()
        },
        count_history=count_history,
        average_duration=average_duration,
    )


@router.get(
    "/tasks-list/{project_id}",
    response_model=TaskListResponse,
)
def get_project_task_list(
    project_id: int,
    _: dict = Depends(get_current_user),
    db: PGConnection = Depends(get_db),
):
    """Return the task hierarchy for a specific project."""
    return _build_task_list_response(project_id, db)


def _chart_to_export_row(project: dict) -> dict:
    """Convert an overview project model into export-friendly values."""
    return {
        "project_id": project.get("project_id"),
        "project_name": project.get("project_name"),
        "jira_project_key": project.get("jira_project_key"),
        "current_progress": (
            f"{project['current_progress'] * 100:.0f}%"
            if project.get("current_progress") is not None
            else ""
        ),
        "changed_since_last_sync": (
            f"{project['changed_since_last_sync'] * 100:+.2f}%"
            if project.get("changed_since_last_sync") is not None
            else ""
        ),
        "last_synced": project.get("last_synced") or "",
        "time_until_next_sync": _format_seconds(
            project.get("time_until_next_sync")
        ),
    }


def _collect_chart_export_rows(
    db: PGConnection,
) -> list[dict]:
    """Collect rows for the overview exports."""
    overview = _build_overview_list_response(db)
    return [
        _chart_to_export_row(project.model_dump())
        for project in overview.configured_projects
    ]


def _chart_table(rows, doc, styles):
    cell_style = ParagraphStyle(
        name="Cell", parent=styles["Normal"], fontName="Helvetica",
        fontSize=9, leading=11, spaceBefore=0, spaceAfter=0,
    )
    table_data = [[CHART_EXPORT_HEADERS[f] for f in CHART_EXPORT_FIELDS]]
    for row in rows:
        table_data.append([
            Paragraph(_escape_text(row.get(field, "")), cell_style)
            for field in CHART_EXPORT_FIELDS
        ])
    table = Table(
        table_data,
        colWidths=[doc.width * ratio for ratio in [0.22, 0.13, 0.17, 0.12, 0.14, 0.22]],
        repeatRows=1,
        hAlign="LEFT",
    )
    style = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#9A78CC")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 12),
        ("ALIGN", (0, 0), (-1, 0), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
        ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#BDBDBD")),
    ])
    for index in range(2, len(table_data), 2):
        style.add("BACKGROUND", (0, index), (-1, index), colors.HexColor("#F9FAFB"))
    table.setStyle(style)
    return table


def _chart_story(rows, db, doc, styles):
    project_ids = [
        row["project_id"] for row in rows
        if row.get("project_id") is not None
    ]
    points = build_avg_completion_series(
        project_ids=project_ids, days=30, db=db,
        get_project_history_fn=get_project_history,
    )
    return [
        PageBreak(),
        Paragraph("Charts -- Past 30 Days", styles["Heading2"]),
        Spacer(1, 12),
        DrawingFlowable(build_project_timeline_bar_drawing(
            rows, width=int(doc.width), height=int(3.2 * inch)
        )),
        Spacer(1, 18),
        DrawingFlowable(build_avg_completion_line_drawing(
            points, width=int(doc.width), height=int(2.7 * inch)
        )),
    ]


def _chart_pdf_response(rows: list[dict], db) -> Response:
    """Render the overview export as a PDF response."""
    buffer = io.BytesIO()
    page_width, page_height = landscape(legal)

    doc = SimpleDocTemplate(
        buffer,
        pagesize=(page_width, page_height),
        leftMargin=0.5 * inch,
        rightMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
        title="Projects Overview",
    )

    styles = getSampleStyleSheet()
    story = [Paragraph("Projects Overview", styles["Title"]), Spacer(1, 12)]

    if not rows:
        story.append(Paragraph("No data to export.", styles["Normal"]))
        doc.build(story)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="overview.pdf"',
            },
        )

    story.append(_chart_table(rows, doc, styles))
    story.extend(_chart_story(rows, db, doc, styles))

    doc.build(story)

    pdf_bytes = buffer.getvalue()
    buffer.close()

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="overview.pdf"'},
    )


@router.get("/overview/export/pdf")
def export_overview_pdf(
    _: dict = Depends(get_current_user),
    __: dict = Depends(require_admin),
    db: PGConnection = Depends(get_db),
) -> Response:
    """Export the overview data as a PDF document."""
    rows = _collect_chart_export_rows(db)
    return _chart_pdf_response(rows, db)


@router.get("/overview/export/csv")
def export_overview_csv(
    _: dict = Depends(get_current_user),
    __: dict = Depends(require_admin),
    db: PGConnection = Depends(get_db),
) -> Response:
    """Export the overview data as CSV."""
    rows = _collect_chart_export_rows(db)

    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CHART_EXPORT_FIELDS)
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {field: row.get(field, "") for field in CHART_EXPORT_FIELDS}
        )

    headers = {
        "Content-Disposition": 'attachment; filename="overview.csv"'
    }
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers=headers,
    )


@router.get("/overview/export/txt")
def export_overview_txt(
    _: dict = Depends(get_current_user),
    __: dict = Depends(require_admin),
    db: PGConnection = Depends(get_db),
) -> Response:
    """Export the overview data as plain text."""
    rows = _collect_chart_export_rows(db)

    lines = [",".join(CHART_EXPORT_FIELDS)]
    for row in rows:
        lines.append(
            ",".join(str(row.get(field, "")) for field in CHART_EXPORT_FIELDS)
        )

    headers = {
        "Content-Disposition": 'attachment; filename="overview.txt"'
    }
    return Response(
        content="\n".join(lines),
        media_type="text/plain",
        headers=headers,
    )


def format_percent(
    value: Optional[float], *,
    decimals: int = 0,
    signed: bool = False
) -> str:
    """Format a numeric value as a percentage string."""
    if value is None:
        return ""
    if signed:
        return f"{value:+.{decimals}f}%"
    return f"{value:.{decimals}f}%"


def _task_to_export_row(task: dict) -> dict:
    """Convert a task model into export-friendly values."""
    status = (task.get("task_status") or "").strip().upper()
    is_not_doing = status == "NOT DOING"

    return {
        "task_priority": task.get("task_priority") or "",
        "task_name": task.get("task_name") or "",
        "task_status": task.get("task_status") or "",
        "progress": "100%" if is_not_doing else format_percent(
            task.get("progress"), decimals=0
        ),
        "last_progress": "100%" if is_not_doing else format_percent(
            task.get("last_progress"), decimals=0
        ),
        "progress_change": "0%" if is_not_doing else format_percent(
            task.get("progress_change"), decimals=2, signed=True
        ),
        "_indent_level": int(task.get("indent_level") or 0),
        "_path": task.get("path") or "",
    }


def _collect_task_export_rows(
    *,
    project_id: int,
    db: PGConnection,
) -> tuple[list[dict], int]:
    """Collect, normalize, and sort task export rows."""
    resp = _build_task_list_response(project_id, db)

    tasks = resp.tasks
    total = int(resp.number_of_tasks or len(tasks))

    rows = [_task_to_export_row(t.model_dump()) for t in tasks]

    rows.sort(
        key=lambda r: [
            int(x) for x in (r["_path"] or "0").split(".") if x.isdigit()
        ]
    )
    return rows, total


def _task_csv_response(
    rows: list[dict],
    total_tasks: int, *,
    filename: str
) -> Response:
    """Render the task export as CSV."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)

    writer.writerow([f"Total Tasks: {total_tasks}"])
    writer.writerow([TASK_EXPORT_HEADERS[f] for f in TASK_EXPORT_FIELDS])

    for r in rows:
        indent = "  " * int(r.get("_indent_level") or 0)
        task_name = f"{indent}{r.get('task_name', '')}"
        writer.writerow([
            r.get("task_priority", ""),
            task_name,
            r.get("task_status", ""),
            r.get("progress", ""),
            r.get("last_progress", ""),
            r.get("progress_change", ""),
        ])

    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )


def _escape_text(value: Optional[object]) -> str:
    """Escape text for safe insertion into a ReportLab paragraph."""
    text = "" if value is None else str(value)
    return (
        text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
    )


def _task_table(rows, doc, base_style):
    table_data = [[TASK_EXPORT_HEADERS[f] for f in TASK_EXPORT_FIELDS]]
    for row in rows:
        indent = int(row.get("_indent_level") or 0)
        name_style = ParagraphStyle(
            name=f"TaskNameIndent{indent}", parent=base_style, leftIndent=indent * 12
        )
        table_data.append([
            Paragraph(
                _escape_text(row.get(field, "")),
                name_style if field == "task_name" else base_style,
            )
            for field in TASK_EXPORT_FIELDS
        ])
    table = Table(
        table_data,
        colWidths=[doc.width * ratio for ratio in [0.14, 0.34, 0.18, 0.11, 0.11, 0.12]],
        repeatRows=1,
        hAlign="LEFT",
    )
    style = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#9A78CC")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 12),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D1D5DB")),
        ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#BDBDBD")),
    ])
    for index in range(2, len(table_data), 2):
        style.add("BACKGROUND", (0, index), (-1, index), colors.HexColor("#F9FAFB"))
    table.setStyle(style)
    return table


def _task_pdf_response(
    rows: list[dict],
    total_tasks: int
) -> Response:
    """Render the task export as a PDF response."""
    buffer = io.BytesIO()
    page_width, page_height = landscape(legal)

    doc = SimpleDocTemplate(
        buffer,
        pagesize=(page_width, page_height),
        leftMargin=0.5 * inch,
        rightMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
        title="Tasks Export",
    )

    styles = getSampleStyleSheet()
    base_cell_style = ParagraphStyle(
        name="CellBase",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=11,
        spaceBefore=0,
        spaceAfter=0,
    )

    story = [
        Paragraph("Tasks Export", styles["Title"]),
        Spacer(1, 6),
        Paragraph(f"Total Tasks: {total_tasks}", styles["Heading3"]),
        Spacer(1, 12),
    ]

    if not rows:
        story.append(Paragraph("No data to export.", styles["Normal"]))
        doc.build(story)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="tasks.pdf"',
            },
        )

    story.append(_task_table(rows, doc, base_cell_style))

    doc.build(story)

    pdf_bytes = buffer.getvalue()
    buffer.close()

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="tasks.pdf"'},
    )


@router.get("/tasks/export/pdf")
def export_tasks_pdf(
    project_id: int = Query(...),
    _: dict = Depends(get_current_user),
    db: PGConnection = Depends(get_db),
) -> Response:
    """Export the task list as a PDF document."""
    rows, total = _collect_task_export_rows(
        project_id=project_id,
        db=db,
    )
    return _task_pdf_response(rows, total)


@router.get("/tasks/export/csv")
def export_tasks_csv(
    project_id: int = Query(...),
    _: dict = Depends(get_current_user),
    db: PGConnection = Depends(get_db),
) -> Response:
    """Export the task list as CSV."""
    rows, total = _collect_task_export_rows(
        project_id=project_id,
        db=db,
    )
    filename = f"tasks_{project_id}.csv"
    return _task_csv_response(rows, total, filename=filename)


@router.get("/tasks/export/txt")
def export_tasks_txt(
    project_id: int = Query(...),
    _: dict = Depends(get_current_user),
    db: PGConnection = Depends(get_db),
) -> Response:
    """Export the task list as plain text."""
    rows, total = _collect_task_export_rows(
        project_id=project_id,
        db=db,
    )

    lines = [f"Total Tasks: {total}"]
    lines.append(
        ",".join(TASK_EXPORT_HEADERS[f] for f in TASK_EXPORT_FIELDS)
    )

    for r in rows:
        indent = "  " * int(r.get("_indent_level") or 0)
        task_name = f"{indent}{r.get('task_name', '')}"
        lines.append(",".join([
            str(r.get("task_priority", "")),
            task_name,
            str(r.get("task_status", "")),
            str(r.get("progress", "")),
            str(r.get("last_progress", "")),
            str(r.get("progress_change", "")),
        ]))

    return Response(
        content="\n".join(lines),
        media_type="text/plain",
        headers={
            "Content-Disposition": (
                f'attachment; filename="tasks_{project_id}.txt"'
            ),
        },
    )


def _task_working_days(start, end, duration):
    """Count completed task working days, excluding weekends and holidays."""

    def duration_days(value):
        try:
            days = float(str(value).strip().removesuffix("d").strip())
        except (TypeError, ValueError):
            return None
        return max(1, round(days))

    normalized_duration = duration_days(duration)
    if normalized_duration is None:
        normalized_duration = duration_days(DEFAULT_TASK_DURATION)
        return normalized_duration

    def parse_date(value):
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        return date.fromisoformat(str(value)[:10])

    try:
        start = parse_date(start) if start is not None else None
        end = parse_date(end) if end is not None else None
    except ValueError:
        start = end = None

    if start is None or end is None or end < start:
        return normalized_duration

    weeks, remainder = divmod((end - start).days + 1, 7)

    return weeks * 5 + sum(
        (start.weekday() + offset) % 7 < 5
        for offset in range(remainder)
    )


def _build_task_weight_response(project_id, rows):
    """Calculate shares from available points and working durations."""
    tasks = []

    for task_id, task_name, raw_points, start_date, end_date, duration in rows:
        try:
            points = Decimal(str(raw_points))
        except (TypeError, ValueError, InvalidOperation):
            points = Decimal(DEFAULT_TASK_STORY_POINTS)

        if not points.is_finite() or points < 0:
            points = Decimal(DEFAULT_TASK_STORY_POINTS)

        tasks.append({
            "task_id": task_id,
            "task_name": task_name,
            "story_points": points,
            "actual_working_days": _task_working_days(
                start_date,
                end_date,
                duration,
            ),
        })

    total_points = sum(
        (
            task["story_points"]
            for task in tasks
            if task["story_points"] is not None
        ),
        Decimal(0),
    )

    total_days = sum(
        task["actual_working_days"]
        for task in tasks
        if task["actual_working_days"] is not None
    )

    for task in tasks:
        points = task["story_points"]
        days = task["actual_working_days"]

        planned = (
            points / total_points * 100 if total_points > 0 else None
        )

        actual = (
            Decimal(days) / Decimal(total_days) * 100
            if total_days > 0 else None
        )

        task["planned_weight_percent"] = (
            float(round(planned, 2))
            if planned is not None
            else None
        )

        task["actual_weight_percent"] = (
            float(round(actual, 2))
            if actual is not None
            else None
        )

        task["weight_variance_percent"] = (
            float(round(actual - planned, 2))
            if actual is not None and planned is not None else None
        )

    return ProjectTaskWeightResponse(
        project_id=project_id,
        tasks=tasks,
    )


@router.get(
    "/task-weight/project/{project_id}",
    response_model=ProjectTaskWeightResponse,
)
def get_project_task_weights(
    project_id: int,
    _: dict = Depends(get_current_user),
    db: PGConnection = Depends(get_db),
):
    """Return planned and actual task weights for a project.

    Only completed leaf tasks are included. Working days count
    Monday–Friday inclusively, without holidays. Missing story points default
    to 3 and missing/invalid durations default to 2d.

    Parent rows are excluded to avoid double-counting rolled-up work.

    Variance is actual minus planned, in percentage points.
    """
    if not get_project_link(db, project_id):
        raise HTTPException(
            status_code=404,
            detail=(
                "No project link found for project ID "
                f"{project_id}."
            ),
        )

    rows = get_completed_leaf_task_weight_rows(
        db,
        project_id,
    )

    return _build_task_weight_response(
        project_id,
        rows,
    )


@router.patch(
    "/projects/{project_id}/go-live-date",
    response_model=UpdateGoLiveResponse,
)
def update_go_live_date(
    project_id: Annotated[int, Path(gt=0)],
    payload: UpdateGoLiveRequest,
    conn=Depends(get_db),
    _: dict = Depends(require_admin),
) -> UpdateGoLiveResponse:
    """Save the go-live date for an existing project."""
    try:
        record = update_project_go_live_date(
            conn,
            project_id=project_id,
            go_live_date=payload.go_live_date,
        )
        if record is None:
            raise HTTPException(status_code=404, detail="Project not found.")

        response = UpdateGoLiveResponse(**record)
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    return response
