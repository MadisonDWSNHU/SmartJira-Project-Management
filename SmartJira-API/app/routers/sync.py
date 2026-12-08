"""Sync local Jira fixture data and manage database-backed schedules."""

import logging
import secrets
from contextlib import closing
from datetime import datetime, time, timedelta, timezone

from fastapi import Depends, Header, HTTPException, Query

from app.connectors.jira import MockJira
from app.database.daemon import send_sync_times_to_daemon
from app.database.grabbers import (
    delete_project_configuration,
    duplicate_sync_project_lock,
    get_project_link,
    get_project_link_by_id,
    get_project_links,
    get_sync_time,
    get_sync_times,
    update_sync_times,
)
from app.database.setup import get_connection
from app.schemas.sync import (
    SyncAllResponse,
    SyncConfigureResponse,
    SyncProjectConfig,
    SyncResponse,
)
from app.sync.core import (
    ProjectBusy,
    ProjectNotFound,
    ensure_mock_project,
    sync_all,
    sync_project,
)
from app.sync.sync_service import SyncError
from app.utils.auth import get_current_user, require_admin
from app.utils.env_config import DAEMON_API_KEY
from app.utils.router_errors import HandledAPIRouter

log = logging.getLogger(__name__)
router = HandledAPIRouter(tags=["sync"])


def verify_api_key(x_api_key: str = Header(...)):
    """Authenticate the local scheduler callback."""
    if not secrets.compare_digest(x_api_key.encode(), DAEMON_API_KEY.encode()):
        raise HTTPException(status_code=401, detail="Invalid API key")


def _reschedule_daemon_jobs():
    try:
        send_sync_times_to_daemon()
    except Exception:
        log.exception("Could not reload sync schedules")


def _timestamp(value):
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _config(row, schedule, project, now):
    sync_times = [schedule.get("sync_time_one"), schedule.get("sync_time_two")]
    candidates = [
        datetime.combine(now.date() + timedelta(days=offset), value)
        for value in sync_times if value is not None
        for offset in (0, 1)
    ]
    next_sync = min((value for value in candidates if value >= now), default=None)
    return SyncProjectConfig(
        id=row["id"],
        project_id=row["project_id"],
        jira_project_key=row["jira_project_key"],
        jira_project_name=project["name"] if project else None,
        last_synced=_timestamp(row["last_synced"]),
        sync_status=row["sync_status"],
        sync_source=row["sync_source"],
        sync_started_at=_timestamp(row["sync_started_at"]),
        sync_finished_at=_timestamp(row["sync_finished_at"]),
        sync_heartbeat_at=_timestamp(row["sync_heartbeat_at"]),
        sync_time_one=sync_times[0].strftime("%H:%M:%S") if sync_times[0] else None,
        sync_time_two=sync_times[1].strftime("%H:%M:%S") if sync_times[1] else None,
        time_until_next_sync=str(next_sync - now).split(".")[0] if next_sync else None,
    )


@router.get("/health")
def health_check():
    """Check that the local Jira fixture can be read."""
    jira = MockJira()
    return {"status": "ready", "source": "mock", "projects": len(jira.projects())}


@router.get("/sync/project-config/", response_model=list[SyncProjectConfig])
def get_sync_project_configs(_: dict = Depends(get_current_user)):
    jira = MockJira()
    with closing(get_connection()) as db:
        projects = get_project_links(db)
        schedules = {row["sync_project_id"]: row for row in get_sync_times(db)}
    now = datetime.now()
    return [
        _config(row, schedules.get(row["project_id"], {}), jira.project(row["jira_project_key"]), now)
        for row in projects
    ]


def _run_project_sync(project_id, source, *, create=True):
    try:
        result = sync_project(project_id, source, create=create)
    except ProjectNotFound as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ProjectBusy as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except SyncError as error:
        raise HTTPException(status_code=500, detail=str(error)) from error
    return SyncResponse(detail="Sync completed", result=result)


@router.post("/sync", response_model=SyncResponse)
def run_manual_sync(project_id: int = Query(gt=0), _: dict = Depends(require_admin)):
    return _run_project_sync(project_id, "api")


@router.post("/sync/all", response_model=SyncAllResponse)
def run_all_syncs(_: dict = Depends(require_admin)):
    results, errors = sync_all()
    detail = "Project syncs completed with errors" if errors else "All project syncs completed"
    return SyncAllResponse(detail=detail, results=results, errors=errors)


@router.post("/sync/daemon", response_model=SyncResponse)
def run_scheduled_sync(
    project_id: int = Query(gt=0),
    _: None = Depends(verify_api_key),
):
    return _run_project_sync(project_id, "daemon", create=False)


def _lock_project(db, project_id):
    if not duplicate_sync_project_lock(db, project_id):
        raise HTTPException(status_code=409, detail="The project is currently being synced.")


def _get_config(db, project_config_id):
    row = get_project_link_by_id(db, project_config_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Sync project configuration not found.")
    _lock_project(db, row["project_id"])
    row = get_project_link_by_id(db, project_config_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Sync project configuration not found.")
    return row


@router.post("/sync/project-config/{project_id}", response_model=SyncProjectConfig)
def create_project_sync_config(
    project_id: int,
    sync_time_one: time,
    sync_time_two: time | None = None,
    _: dict = Depends(require_admin),
):
    project = MockJira().project(str(project_id))
    if project is None or int(project["id"]) != project_id:
        raise HTTPException(status_code=404, detail="Mock Jira project not found.")
    with closing(get_connection()) as db, db:
        _lock_project(db, project_id)
        if get_sync_time(db, project_id):
            raise HTTPException(status_code=409, detail="A schedule already exists for this project.")
        ensure_mock_project(db, project)
        update_sync_times(db, project_id, sync_time_one, sync_time_two)
        row = get_project_link(db, project_id)
        schedule = get_sync_time(db, project_id)
    _reschedule_daemon_jobs()
    return _config(row, schedule, project, datetime.now())


@router.put("/sync/project-config/{project_config_id}", response_model=SyncConfigureResponse)
def update_sync_project_config(
    project_config_id: int,
    sync_time_one: time | None = None,
    sync_time_two: time | None = None,
    clear_sync_time_two: bool = False,
    _: dict = Depends(require_admin),
):
    with closing(get_connection()) as db, db:
        project_id = _get_config(db, project_config_id)["project_id"]
        schedule = get_sync_time(db, project_id) or {}
        primary = sync_time_one if sync_time_one is not None else schedule.get("sync_time_one")
        secondary = sync_time_two if sync_time_two is not None else schedule.get("sync_time_two")
        update_sync_times(db, project_id, primary, None if clear_sync_time_two else secondary)
    _reschedule_daemon_jobs()
    return {"detail": "Sync project configuration updated."}


@router.delete("/sync/project-config/{project_config_id}", response_model=SyncConfigureResponse)
def delete_sync_project_config(project_config_id: int, _: dict = Depends(require_admin)):
    with closing(get_connection()) as db, db:
        _get_config(db, project_config_id)
        delete_project_configuration(db, project_config_id)
    _reschedule_daemon_jobs()
    return {"detail": "Sync project configuration deleted."}
