"""Value normalization helpers used by the sync"""

from __future__ import annotations

from math import isfinite
from datetime import date, datetime, timedelta, timezone
from typing import Any


DEFAULT_START_DATE = "2026-06-30"
DEFAULT_DURATION = "2d"
DEFAULT_STORY_POINTS = 3
HOURS_PER_WORKDAY = 8
INACTIVE_STATUS_NAMES = {"not doing", "cancelled", "canceled"}


def normalize_to_string(value: Any) -> str:
    """Normalize a value for case-insensitive comparisons."""
    return str(value or '').strip().casefold()


def story_points(value: Any) -> int | None:
    """Return Jira Story Points in the integer shape used by the DB."""
    if value is None or isinstance(value, bool) or value == '':
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else None


def duration_to_hours(value: Any) -> int | None:
    """Convert a normalized day duration such as ``2d`` to effort hours."""
    if value in (None, ""):
        return None
    try:
        days = float(str(value).strip().removesuffix("d").strip())
    except (TypeError, ValueError):
        return None
    return round(days * HOURS_PER_WORKDAY)


def percent_complete(value: Any) -> float | None:
    """Return a Jira progress value as a fraction from zero to one."""
    if isinstance(value, dict):
        value = value.get("value")
    try:
        text = str(value).strip()
        number = float(text.removesuffix("%"))
    except (TypeError, ValueError):
        return None
    if not isfinite(number):
        return None
    if text.endswith("%") or number > 1:
        number /= 100
    return min(max(number, 0), 1)


def jira_date(value: Any) -> date | None:
    """Parse Jira date/date-time values without changing their calendar day."""
    if not value:
        return None
    if isinstance(value, dict):
        value = value.get("value")
    text = str(value).strip()
    try:
        return datetime.fromisoformat(text.replace('Z', '+00:00')).date()
    except ValueError:
        try:
            return datetime.strptime(text[:10], '%Y-%m-%d').date()
        except ValueError:
            return None


def schedule_values(
        fields: dict[str, Any],
        field_ids: dict[str, str],
) -> tuple[str, str, str | None]:
    """Return the normalized start date, duration, and selected end date."""
    start_dates = [
        parsed for parsed in (
            jira_date(fields.get(field_ids.get('start'))),
            jira_date(fields.get(field_ids.get('actual_start'))),
            jira_date(fields.get(field_ids.get('target_start'))),
            jira_date(fields.get(field_ids.get('planned_start'))),
        ) if parsed is not None
    ]
    selected_start = jira_date(fields.get(field_ids.get("start")))
    if selected_start is None and start_dates:
        selected_start = min(start_dates)
    end_value = fields.get(field_ids.get('end'))
    planned_end_value = fields.get(field_ids.get('planned_end'))
    end_date = jira_date(end_value)
    planned_end_date = jira_date(planned_end_value)
    selected_end = end_date or planned_end_date
    normalized_end = selected_end.isoformat() if selected_end else None
    if selected_start is None:
        return (DEFAULT_START_DATE, DEFAULT_DURATION, normalized_end)
    if selected_end is None or selected_end < selected_start:
        return (selected_start.isoformat(), DEFAULT_DURATION, normalized_end)
    working_days = 0
    current = selected_start
    while current <= selected_end:
        if current.weekday() < 5:
            working_days += 1
        current += timedelta(days=1)
    return (
        selected_start.isoformat(),
        f'{max(working_days, 1)}d',
        normalized_end,
    )


def planned_schedule_values(
    fields: dict[str, Any],
    field_ids: dict[str, str],
) -> tuple[str | None, str | None, str | None]:
    """Return the planned start, duration, and inclusive end date."""
    planned_start = jira_date(fields.get(field_ids.get("planned_start")))
    if planned_start is None:
        return None, None, None

    duration = fields.get(field_ids.get("planned_duration"))
    if isinstance(duration, dict):
        duration = duration.get("value")
    days = story_points(str(duration).strip().removesuffix("d"))
    if days is not None and days < 0:
        days = None
    planned_end = jira_date(fields.get(field_ids.get("planned_end")))
    if planned_end and planned_end < planned_start:
        planned_end = None
    if days is None and planned_end:
        days = sum(
            (planned_start + timedelta(days=offset)).weekday() < 5
            for offset in range((planned_end - planned_start).days + 1)
        ) or 1
    if days is None:
        points = story_points(fields.get(field_ids.get("story_points")))
        days = points if points is not None and points >= 0 else DEFAULT_STORY_POINTS
    planned_end = planned_end or planned_finish(planned_start, days)
    return planned_start.isoformat(), f"{days}d", planned_end.isoformat()


def planned_finish(start: date, duration_days: int) -> date:
    """Count the first working day as day one."""
    if duration_days == 0:
        return start

    current = start
    remaining = duration_days
    while True:
        if current.weekday() < 5:
            remaining -= 1
            if remaining == 0:
                return current
        current += timedelta(days=1)


def actual_schedule_values(
    issue: dict[str, Any],
    field_ids: dict[str, str] | None = None,
) -> tuple[str | None, str | None, str | None]:
    """Derive actual dates and duration for the latest Jira work cycle."""
    reset_statuses = {
        "open",
        "to do",
        "not started",
        "cancelled",
        "canceled",
        "not doing"
    }
    active = {"in progress", "dev in progress", "uat testing"}
    done = {"completed", "done", "closed", "deployed"}
    start_statuses = reset_statuses | done
    completion_sources = reset_statuses | active | {"blocked", "on hold", "paused"}

    def status_name(value: Any) -> str:
        return " ".join(
            normalize_to_string(value).replace("_", " ").replace("-", " ").split()
        )

    transitions = []
    changelog = issue.get("changelog") or {}
    for history in changelog.get("histories") or []:
        timestamp = history.get("created")
        try:
            if isinstance(timestamp, (int, float)):
                seconds = timestamp / 1000 if abs(timestamp) >= 10**12 else timestamp
                created = datetime.fromtimestamp(seconds, tz=timezone.utc)
            else:
                created = datetime.fromisoformat(timestamp or "")
        except (TypeError, ValueError, OverflowError, OSError):
            continue
        for item in history.get("items") or []:
            if "status" in {
                normalize_to_string(item.get("fieldId")),
                normalize_to_string(item.get("field")),
            }:
                transitions.append((
                    created,
                    status_name(item.get("fromString")),
                    status_name(item.get("toString")),
                ))

    transitions.sort(
        key=lambda transition: transition[0].replace(tzinfo=timezone.utc)
        if transition[0].tzinfo is None else transition[0]
    )
    actual_start = None
    actual_end = None
    for created, previous, current in transitions:
        if current in reset_statuses:
            actual_start = None
            actual_end = None
        elif current in active and previous in start_statuses:
            actual_start = created.date()
            actual_end = None
        elif previous in completion_sources and current in done:
            actual_start = actual_start or created.date()
            actual_end = created.date()

    fields = issue.get("fields") or {}
    field_ids = field_ids or {}
    if not transitions:
        actual_start = jira_date(fields.get(field_ids.get("actual_start")))
        actual_end = jira_date(fields.get(field_ids.get("actual_end", field_ids.get("end"))))

    duration = None
    if actual_start and actual_end and actual_end >= actual_start:
        duration = f"{max((actual_end - actual_start).days, 1)}d"

    current_status = status_name(
        (issue.get("fields", {}).get("status") or {}).get("name")
    )
    if current_status in INACTIVE_STATUS_NAMES:
        return None, None, None

    return (
        actual_start.isoformat() if actual_start else None,
        actual_end.isoformat() if actual_end else None,
        duration,
    )


def latest_completed_status_date(issue: dict[str, Any]) -> str | None:
    """Return the latest Jira status-transition date into a done state."""
    completed = latest_status_transition(issue, {"completed", "done", "closed", "deployed"})
    return completed.date().isoformat() if completed else None


def latest_status_transition(
    issue: dict[str, Any], statuses: set[str]
) -> datetime | None:
    """Return the latest timestamp for a transition into any requested status."""

    def status_name(value: Any) -> str:
        return " ".join(
            normalize_to_string(value)
            .replace("_", " ")
            .replace("-", " ")
            .split()
        )

    transitions = []
    for history in (issue.get("changelog") or {}).get("histories") or []:
        timestamp = history.get("created")
        try:
            if isinstance(timestamp, (int, float)):
                seconds = timestamp / 1000 if abs(timestamp) >= 10**12 else timestamp
                created = datetime.fromtimestamp(seconds, tz=timezone.utc)
            else:
                created = datetime.fromisoformat(timestamp or "")
        except (TypeError, ValueError, OverflowError, OSError):
            continue

        for item in history.get("items") or []:
            if "status" not in {
                normalize_to_string(item.get("fieldId")),
                normalize_to_string(item.get("field")),
            }:
                continue
            if status_name(item.get("toString")) in statuses:
                transitions.append(created if created.tzinfo else created.replace(tzinfo=timezone.utc))

    return max(transitions, default=None)


def normalize_jira_issue(
        issue: dict[str, Any],
        field_ids: dict[str, str],
) -> dict[str, Any]:
    """Normalize Jira values used by the database."""
    if issue.get('id') is None:
        raise ValueError('Jira issue is missing its ID')

    fields = issue.get('fields') or {}

    def named_value(value: Any) -> str | None:
        if not isinstance(value, dict):
            return None
        name = value.get('name')
        return str(name) if name is not None else None

    def optional_text(value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    def assignee_values(value: Any) -> dict[str, str | None]:
        if not isinstance(value, dict):
            return {
                'assignee_acc_id': None,
                'assignee_name': None,
                'assignee_email': None,
            }
        return {
            'assignee_acc_id': optional_text(value.get('accountId')),
            'assignee_name': optional_text(value.get('displayName')),
            'assignee_email': optional_text(value.get('emailAddress')),
        }

    def identity(value: Any) -> dict[str, str | None] | None:
        if not isinstance(value, dict):
            return None
        return {
            'id': str(value['id']) if value.get('id') is not None else None,
        }

    links = []
    for link in fields.get('issuelinks') or []:
        link_type = link.get('type') if isinstance(link, dict) else None
        if (not isinstance(link_type, dict)
                or link_type.get('name') != 'Blocks'):
            continue
        inward_issue = link.get('inwardIssue')
        if (isinstance(inward_issue, dict)
                and inward_issue.get('id') is not None):
            links.append(str(inward_issue['id']))

    start_date, duration, end_date = schedule_values(fields, field_ids)
    actual_start, actual_end, actual_duration = actual_schedule_values(issue, field_ids)
    planned_start, planned_duration, planned_end = planned_schedule_values(
        fields, field_ids
    )
    team = fields.get(field_ids.get("team"))
    baseline_start = jira_date(fields.get(field_ids.get("baseline_start")))
    baseline_end = jira_date(fields.get(field_ids.get("baseline_end")))
    normalized = {
        'id': str(issue['id']),
        'key': str(issue['key']) if issue.get('key') is not None else None,
        'name': fields.get('summary'),
        'team': named_value(team) if isinstance(team, dict) else optional_text(team),
        'status': named_value(fields.get('status')),
        'priority': named_value(fields.get('priority')),
        **assignee_values(fields.get(field_ids.get('assignee', 'assignee')) or fields.get('assignee')),
        'parent': identity(fields.get('parent')),
        'issue_type': named_value(fields.get('issuetype')),
        'issuelinks': sorted(set(links)),
        'start_date': start_date,
        'actual_start': actual_start,
        'actual_end': actual_end,
        'actual_duration': actual_duration,
        "planned_start": planned_start,
        "planned_duration": planned_duration,
        "planned_end": planned_end,
        "baseline_start": baseline_start.isoformat() if baseline_start else None,
        "baseline_end": baseline_end.isoformat() if baseline_end else None,
        'end_date': end_date,
        'percentage_complete': percent_complete(fields.get(field_ids['percent'])),
        'story_points': story_points(fields.get(field_ids['story_points'])),
        'timeestimate': duration,
        'effort_hours': duration_to_hours(duration),
    }
    return normalized
