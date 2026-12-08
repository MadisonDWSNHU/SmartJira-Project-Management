"""Export helpers for building database-backed report charts and tables."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from typing import Any, Callable, Iterable, Optional

from reportlab.graphics import renderPDF
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.platypus import Flowable

from app.database.setup import get_connection

TASK_EXPORT_FIELDS = [
    "task_priority",
    "task_name",
    "task_status",
    "progress",
    "last_progress",
    "progress_change",
]

TASK_EXPORT_HEADERS = {
    "task_priority": "Priority",
    "task_name": "Task Name",
    "task_status": "Status",
    "progress": "Progress",
    "last_progress": "Last %",
    "progress_change": "Since Sync",
}


def get_db():
    """Yield a database connection and close it when the caller is done."""
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


class DrawingFlowable(Flowable):
    """Wrap a ReportLab drawing so it can be used as a platypus flowable."""

    def __init__(self, drawing):
        """Store the drawing and mirror its dimensions."""
        super().__init__()
        self.drawing = drawing
        self.width = getattr(drawing, "width", 0)
        self.height = getattr(drawing, "height", 0)

    def wrap(self, availWidth, availHeight):
        """Return the drawing dimensions for layout."""
        _ = (availWidth, availHeight)
        return self.width, self.height

    def draw(self):
        """Render the drawing onto the current canvas."""
        renderPDF.draw(self.drawing, self.canv, 0, 0)


CHART_EXPORT_FIELDS = [
    "project_name",
    "jira_project_key",
    "current_progress",
    "changed_since_last_sync",
    "last_synced",
    "time_until_next_sync",
]


def _format_seconds(seconds: Optional[int]) -> str:
    """Format a duration in seconds as HH:MM:SS."""
    if seconds is None:
        return ""
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02}:{minutes:02}:{secs:02}"


def _coerce_history_day(value: Any) -> date | None:
    """Convert a history timestamp value into a date when possible."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and value:
        try:
            return datetime.fromisoformat(value.replace("Z", "")[:19]).date()
        except ValueError:
            return None
    return None


def _coerce_percent_complete(value: Any) -> float:
    """Convert a percent-complete value to a float, defaulting to zero."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


CHART_EXPORT_HEADERS = {
    "project_name": "Project",
    "jira_project_key": "Linked Jira Project",
    "current_progress": "Current Progress",
    "changed_since_last_sync": "Progress Change",
    "last_synced": "Last Synced",
    "time_until_next_sync": "Time until next sync (HH:MM:SS)",
}


def build_project_timeline_bar_drawing(
    rows: list[dict],
    *,
    width: int = 900,
    height: int = 320,
) -> Drawing:
    """Build a bar chart for project progress values."""
    drawing = Drawing(width, height)

    chart = VerticalBarChart()
    chart.x = 55
    chart.y = 70
    chart.width = width - 90
    chart.height = height - 130

    labels: list[str] = []
    values: list[float] = []

    for r in rows:
        labels.append(r.get("project_name") or "")
        v = r.get("current_progress", "")
        percent = 0.0
        if isinstance(v, str):
            stripped = v.strip()
            if stripped.endswith("%"):
                stripped = stripped.rstrip("%")
            try:
                percent = float(stripped)
            except ValueError:
                percent = 0.0
        else:
            try:
                percent = float(v)
            except (TypeError, ValueError):
                percent = 0.0

        if percent <= 1.0:
            percent *= 100.0
        values.append(max(0.0, min(100.0, percent)))

    chart.data = [values]
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.angle = 30
    chart.categoryAxis.labels.boxAnchor = "ne"
    chart.categoryAxis.labels.fontSize = 10
    chart.categoryAxis.labels.dy = -18

    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = 100
    chart.valueAxis.valueStep = 20

    chart.bars[0].fillColor = colors.HexColor("#9A78CC")

    drawing.add(chart)
    return drawing


def build_avg_completion_series(
    *,
    project_ids: list[int],
    days: int,
    db: Any,
    get_project_history_fn: Callable[[int, int, Any], Iterable[Any]],
) -> list[tuple[date, float]]:
    """Build a daily average completion series across the requested
    projects."""
    if not project_ids:
        return []

    daily: dict[date, list[float]] = defaultdict(list)
    all_vals: list[float] = []

    for pid in project_ids:
        for entry in get_project_history_fn(pid, days, db):
            day = _coerce_history_day(getattr(entry, "sync_time", None))
            if day is None:
                continue

            val = _coerce_percent_complete(
                getattr(entry, "percent_complete", 0)
            )
            daily[day].append(val)
            all_vals.append(val)

    if all_vals and max(all_vals) <= 1.0:
        for day in list(daily.keys()):
            daily[day] = [v * 100.0 for v in daily[day]]

    points: list[tuple[date, float]] = []
    for day in sorted(daily.keys()):
        vals = daily[day]
        avg = sum(vals) / len(vals) if vals else 0.0
        points.append((day, avg))

    return points


def build_avg_completion_line_drawing(
    points: list[tuple[date, float]],
    *,
    width: int = 900,
    height: int = 220,
) -> Drawing:
    """Build a line chart for average completion values over time."""
    drawing = Drawing(width, height)

    chart = HorizontalLineChart()
    chart.x = 55
    chart.y = 45
    chart.width = width - 90
    chart.height = height - 90

    chart.data = [[p[1] for p in points]] if points else [[0]]
    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = 100
    chart.valueAxis.valueStep = 20

    chart.categoryAxis.categoryNames = (
        [p[0].strftime("%m/%d") for p in points] if points else []
    )
    chart.categoryAxis.labels.angle = 45
    chart.categoryAxis.labels.boxAnchor = "ne"

    chart.lines[0].strokeColor = colors.HexColor("#9A78CC")
    chart.lines[0].strokeWidth = 3

    drawing.add(chart)
    return drawing
