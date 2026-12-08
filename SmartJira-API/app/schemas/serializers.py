"""Pydantic schemas for export and reporting payloads."""

from datetime import datetime, date
from typing import List, Optional

from pydantic import BaseModel, Field
from typing_extensions import Annotated


class ProjectHistoryEntry(BaseModel):
    """Single history entry for a project."""

    percent_complete: Annotated[float, Field(ge=0, le=1)]
    sync_time: datetime
    average_duration: Optional[str] = None
    # Internal marker used to keep a project's initial sync out of change
    # calculations. It is excluded from serialized API responses.
    is_first_sync: bool = Field(default=False, exclude=True)
    first_sync_percent_complete: Optional[float] = Field(
        default=None, exclude=True
    )
    is_synthetic: bool = Field(default=False, exclude=True)
    last_percent_complete: Optional[float] = Field(
        default=None, exclude=True
    )
    last_average_duration: Optional[str] = Field(
        default=None, exclude=True
    )
    tasks_added: int = Field(default=0, exclude=True)


class ProjectHistoryResponse(BaseModel):
    """Daily or hourly history for one project."""

    range: str
    unit: str
    history: list[dict] = Field(default_factory=list)
    tasks_added: list[dict] = Field(default_factory=list)


class DailyAveragesResponse(BaseModel):
    """Response payload containing progress trend history."""

    range: str
    unit: str
    aggregation: str
    summary: dict
    history: list[dict]
    scope_changes: list[dict]
    projects_added: list[dict] = Field(default_factory=list)
    tasks_added: list[dict] = Field(default_factory=list)


class DailyDurationAveragesResponse(BaseModel):
    """Response payload containing duration trend history."""

    range: str
    unit: str
    aggregation: str
    summary: dict
    history: list[dict]
    scope_changes: list[dict]
    projects_added: list[dict] = Field(default_factory=list)
    tasks_added: list[dict] = Field(default_factory=list)


class DailyTaskHistoryResponse(BaseModel):
    """Daily task completion or blocked-task counts for a project."""

    daily_counts: dict[str, int]


class TotalEstimateProjectListResponse(BaseModel):
    """Response payload listing project IDs with total estimates."""

    project_ids: List[int]


class HistogramConfigureResponse(BaseModel):
    """Response payload for histogram configuration endpoints."""

    detail: Optional[str]


class DaysLeftEntry(BaseModel):
    """One schedule-status value for a task's baseline timeline."""

    status: str
    days: Optional[int] = None


class TaskPredecessor(BaseModel):
    """One predecessor relationship for a task."""
    predecessor_task_mapping_id: int
    task_id: Optional[int] = None
    name: Optional[str] = None
    dependency_type: Optional[str] = None
    lag: Optional[int] = None


class TaskFormatted(BaseModel):
    """Normalized task data used for export and reporting."""

    task_id: Optional[int]
    jira_issue_id: Optional[str]
    issue_key: Optional[str]
    issue_type: Optional[str] = None
    parent_issue_id: Optional[str]
    task_name: str
    task_status: Optional[str]
    task_priority: Optional[str]
    assignee: Optional[str] = None
    assignee_email: Optional[str] = None
    team: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    duration: Optional[str] = None
    actual_start: Optional[str] = None
    actual_duration: Optional[str] = None
    actual_end: Optional[str] = None
    planned_start: Optional[str] = None
    planned_duration: Optional[str] = None
    planned_end: Optional[str] = None
    baseline_start: Optional[str] = None
    baseline_end: Optional[str] = None
    days_left: List[DaysLeftEntry] = Field(default_factory=list)
    story_points: Optional[int] = None
    progress: Optional[float]
    last_progress: Optional[float]
    progress_change: Optional[float]
    indent_level: Annotated[int, Field(ge=0)] = 0
    path: Optional[str]
    has_children: bool = False
    has_not_doing_parent: bool = False
    predecessors: List[TaskPredecessor] = Field(default_factory=list)


class AssigneeTaskMetrics(BaseModel):
    """Cumulative task counts for one assignee."""

    completed_tasks: Annotated[int, Field(ge=0)] = 0
    in_progress_tasks: Annotated[int, Field(ge=0)] = 0
    blocked_tasks: Annotated[int, Field(ge=0)] = 0
    open_tasks: Annotated[int, Field(ge=0)] = 0


class TaskListResponse(BaseModel):
    """Response payload containing formatted task rows."""

    tasks: List[TaskFormatted]
    number_of_tasks: Annotated[int, Field(ge=0)]
    completed_task_count: Annotated[int, Field(ge=0)] = 0
    remaining_tasks_count: Annotated[int, Field(ge=0)] = 0
    in_progress_tasks_count: Annotated[int, Field(ge=0)] = 0
    open_tasks_count: Annotated[int, Field(ge=0)] = 0
    blocked_task_count: Annotated[int, Field(ge=0)] = 0
    assignee_metrics: dict[str, AssigneeTaskMetrics] = Field(
        default_factory=dict
    )
    count_history: list[dict] = Field(default_factory=list)
    average_duration: Optional[float] = None


class OverviewResponse(BaseModel):
    """Summary information for a configured project overview."""

    id: int
    project_id: int
    project_name: Optional[str]
    jira_project_key: str
    current_progress: Optional[float]
    changed_since_last_sync: Optional[float]
    last_synced: Optional[str]
    time_until_next_sync: Optional[int]
    assignees: list[str] = Field(default_factory=list)
    project_start_date: str | None = None
    go_live_date: date | None = None
    project_health: str | None = None


class OverviewListResponse(BaseModel):
    """Response payload containing all configured project overviews."""

    configured_projects: List[OverviewResponse]
    number_of_projects: Annotated[int, Field(ge=0)]


class TaskWeightItem(BaseModel):
    """One task's planned and actual shares of project working time."""

    task_id: int
    task_name: Optional[str]
    story_points: Optional[float]
    actual_working_days: Optional[int]
    planned_weight_percent: Optional[float]
    actual_weight_percent: Optional[float]
    weight_variance_percent: Optional[float]


class ProjectTaskWeightResponse(BaseModel):
    """Task weights for one project."""

    project_id: int
    tasks: list[TaskWeightItem] = Field(default_factory=list)


class UpdateGoLiveRequest(BaseModel):
    """Payload for updating a go live date."""
    go_live_date: date | None


class UpdateGoLiveResponse(BaseModel):
    """Response payload for an updated go Live date."""
    project_id: int
    go_live_date: date | None
