"""Responses for mock Jira synchronization and schedules."""

from pydantic import BaseModel


class SyncResult(BaseModel):
    updated_tasks: int
    skipped_tasks: int
    deleted_tasks: int


class SyncResponse(BaseModel):
    detail: str
    result: SyncResult


class SyncAllResponse(BaseModel):
    detail: str
    results: dict[int, SyncResult]
    errors: dict[int, str]


class SyncConfigureResponse(BaseModel):
    detail: str


class SyncProjectConfig(BaseModel):
    id: int
    project_id: int
    jira_project_key: str
    jira_project_name: str | None
    last_synced: str | None
    sync_status: str
    sync_source: str | None
    sync_started_at: str | None
    sync_finished_at: str | None
    sync_heartbeat_at: str | None
    sync_time_one: str | None
    sync_time_two: str | None
    time_until_next_sync: str | None
