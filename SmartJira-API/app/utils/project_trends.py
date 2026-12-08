"""Helpers for querying and filling project history trends."""

from calendar import monthrange
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from psycopg2.extensions import connection as PGConnection
from psycopg2.extras import RealDictCursor

from app.schemas.serializers import ProjectHistoryEntry


REPORT_TIMEZONE = ZoneInfo("America/New_York")


def local_sync_date(value) -> date:
    """Return a sync timestamp's calendar date in the reporting timezone."""
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
        if value.tzinfo is None:
            return value.date()
    if value.tzinfo is None:
        value = value.replace(tzinfo=REPORT_TIMEZONE)
    return value.astimezone(REPORT_TIMEZONE).date()


def local_sync_hour(value) -> datetime:
    """Return a sync timestamp rounded down to the reporting-timezone hour."""
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        value = value.replace(tzinfo=REPORT_TIMEZONE)
    return value.astimezone(REPORT_TIMEZONE).replace(
        minute=0, second=0, microsecond=0
    )


def get_project_trend_values(history) -> dict[str, float]:
    """Return current, daily, weekly, and monthly completion values."""

    # Determine the comparison dates.
    today = datetime.now(REPORT_TIMEZONE).date()

    previous_month_end = today.replace(day=1) - timedelta(days=1)
    previous_month_date = previous_month_end.replace(
        day=min(
            today.day,
            monthrange(
                previous_month_end.year,
                previous_month_end.month,
            )[1],
        )
    )

    # Index the daily history.
    daily_values = {
        local_sync_date(entry.sync_time): float(entry.percent_complete)
        for entry in history
    }

    latest_value = (
        daily_values.get(max(daily_values), 0.0)
        if daily_values
        else 0.0
    )

    def value_for(day):
        """Return a dated value, falling back to the latest known value."""
        return daily_values.get(day, latest_value)

    # Return the existing decimal values.
    return {
        "Project % Complete": value_for(today),
        "Previous Day % Complete": value_for(today - timedelta(days=1)),
        "Previous Week % Complete": value_for(today - timedelta(days=7)),
        "Previous Month % Complete": value_for(previous_month_date),
    }


def daterange(start_date: date, end_date: date):
    """Yield each date between ``start_date`` and ``end_date``."""
    days = int((end_date - start_date).days)
    for n in range(days):
        yield start_date + timedelta(n)


def _fill_history_gaps(rows, latest_before_window, days_before_today):
    """Keep the latest daily row and fill missing days with prior values."""
    start_date = (
        datetime.now(REPORT_TIMEZONE) - timedelta(days=days_before_today)
    ).date()
    end_date = datetime.now(REPORT_TIMEZONE).date() + timedelta(days=1)
    last_percent_complete = (
        latest_before_window["percent_complete"]
        if latest_before_window
        else 0
    )
    last_average_duration = (
        latest_before_window.get("average_duration")
        if latest_before_window
        else None
    )
    first_actual_sync = min(
        (row["sync_time"] for row in rows),
        default=None,
    )

    for day in daterange(start_date, end_date):
        day_str = day.strftime("%Y-%m-%d")
        day_list = [
            row for row in rows
            if local_sync_date(row["sync_time"]).isoformat() == day_str
        ]
        if len(day_list) > 1:
            first_day_entry = day_list[0]
            last_entry = day_list[-1]
            rows = [
                row for row in rows
                if not (
                    local_sync_date(row["sync_time"]).isoformat() == day_str
                    and row != last_entry
                )
            ]
            if (
                latest_before_window is None
                and first_actual_sync is not None
                and first_day_entry["sync_time"] == first_actual_sync
            ):
                last_entry["first_sync_percent_complete"] = (
                    first_day_entry["percent_complete"]
                )
            day_list = [last_entry]
        if day_list:
            last_percent_complete = day_list[0]["percent_complete"]
            last_average_duration = day_list[0].get("average_duration")
            if (
                latest_before_window is None
                and first_actual_sync is not None
                and day_list[0]["sync_time"] == first_actual_sync
            ):
                day_list[0]["is_first_sync"] = True
        else:
            rows.append({
                "percent_complete": last_percent_complete,
                "average_duration": last_average_duration,
                "sync_time": f"{day_str} 00:00:00",
                "is_synthetic": True,
            })
    rows.sort(key=lambda row: str(row["sync_time"]))
    return rows


def get_project_history(
    project_id: int,
    amt_of_days_before_today: int,
    db: PGConnection,
    fill_gaps: bool = True,
):
    """Return daily history entries for a project, filling missing days."""

    cursor = db.cursor()
    local_today = datetime.now(REPORT_TIMEZONE).date()
    window_start = local_today - timedelta(days=amt_of_days_before_today)
    window_end = local_today + timedelta(days=1)

    cursor.execute(
        """
        SELECT id, percent_complete, average_duration,
               last_percent_complete, last_average_duration,
               snapshot_counts->>'tasks_added' AS tasks_added,
               sync_time
        FROM history
        WHERE project_id = %s
        AND (sync_time AT TIME ZONE 'America/New_York')::date < %s
        ORDER BY id DESC
        LIMIT 1;
        """,
        (project_id, window_start),
    )
    latest_before_window = cursor.fetchone()

    cursor.execute(
        """
        SELECT id, percent_complete, average_duration,
               last_percent_complete, last_average_duration,
               snapshot_counts->>'tasks_added' AS tasks_added,
               sync_time
        FROM history
        WHERE project_id = %s
        AND (sync_time AT TIME ZONE 'America/New_York')::date >= %s
        AND (sync_time AT TIME ZONE 'America/New_York')::date < %s
        ORDER BY id ASC;
        """,
        (project_id, window_start, window_end),
    )
    rows = cursor.fetchall()
    if fill_gaps:
        rows = _fill_history_gaps(
            rows, latest_before_window, amt_of_days_before_today
        )
    return [
        ProjectHistoryEntry(
            percent_complete=row["percent_complete"],
            sync_time=row["sync_time"],
            average_duration=row.get("average_duration"),
            last_percent_complete=row.get("last_percent_complete"),
            last_average_duration=row.get("last_average_duration"),
            tasks_added=int(row.get("tasks_added") or 0),
            is_first_sync=row.get("is_first_sync", False),
            first_sync_percent_complete=row.get(
                "first_sync_percent_complete"
            ),
            is_synthetic=row.get("is_synthetic", False),
        )
        for row in rows
    ]


def get_daily_task_completions(
    project_id: int,
    db,
    days_back: int = 30,
) -> dict[str, int]:
    """Return daily completion counts, including zero-count days."""

    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=days_back)

    start_time = datetime.combine(
        start_date, datetime.min.time(), tzinfo=timezone.utc
    )
    end_time = datetime.combine(
        today + timedelta(days=1),
        datetime.min.time(),
        tzinfo=timezone.utc,
    )

    with db.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT
                (completed_at AT TIME ZONE 'UTC')::date AS completion_date,
                COUNT(*) AS tasks_completed
            FROM task_completion_history
            WHERE project_id = %s
              AND completed_at >= %s
              AND completed_at < %s
            GROUP BY 1
            ORDER BY 1
            """,
            (project_id, start_time, end_time),
        )
        counts = {
            row["completion_date"]: int(row["tasks_completed"])
            for row in cursor.fetchall()
        }

    return {
        (start_date + timedelta(days=offset)).isoformat():
            counts.get(start_date + timedelta(days=offset), 0)
        for offset in range(days_back + 1)
    }


def get_daily_task_blocked(
    project_id: int,
    db,
    days_back: int = 30,
) -> dict[str, int]:
    """Return daily counts of tasks entering Blocked status."""

    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=days_back)
    start_time = datetime.combine(
        start_date, datetime.min.time(), tzinfo=timezone.utc
    )
    end_time = datetime.combine(
        today + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc
    )

    with db.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT
                (blocked_at AT TIME ZONE 'UTC')::date AS blocked_date,
                COUNT(*) AS tasks_blocked
            FROM task_blocked_history
            WHERE project_id = %s
              AND blocked_at >= %s
              AND blocked_at < %s
            GROUP BY 1
            ORDER BY 1
            """,
            (project_id, start_time, end_time),
        )
        counts = {
            row["blocked_date"]: int(row["tasks_blocked"])
            for row in cursor.fetchall()
        }

    return {
        (start_date + timedelta(days=offset)).isoformat():
            counts.get(start_date + timedelta(days=offset), 0)
        for offset in range(days_back + 1)
    }
