"""Seed and refresh PostgreSQL project data from mock Jira."""

import logging
from contextlib import closing

from app.connectors.jira import MockJira
from app.database.grabbers import (
    claim_project_sync,
    duplicate_sync_project_lock,
    finish_project_sync,
    get_project_link,
)
from app.database.setup import get_connection
from app.sync.sync_service import SyncError, _SyncService

log = logging.getLogger(__name__)


class ProjectNotFound(SyncError):
    """The requested project is absent from the fixture or configuration."""


class ProjectBusy(SyncError):
    """Another transaction is modifying the project's sync configuration."""


def ensure_mock_project(db, project):
    """Create a local project record using the fixture's stable Jira ID."""
    project_id = int(project["id"])
    with db.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO project_link (
                project_id, jira_project_key, go_live_date, last_synced,
                total_estimate_id, created_at
            )
            VALUES (%s, %s, %s, NULL, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (project_id) DO UPDATE
            SET jira_project_key = EXCLUDED.jira_project_key
            """,
            (project_id, project["key"], project.get("go_live_date"), project_id),
        )


def sync_project(project_id, source="api", jira=None, *, create=True):
    """Refresh one mock project while holding its PostgreSQL advisory lock."""
    jira = jira or MockJira()
    project = jira.project(str(project_id))
    if project is None or int(project["id"]) != project_id:
        raise ProjectNotFound(f"Mock Jira project {project_id} was not found.")
    issues = jira.issues(project["key"])

    with closing(get_connection()) as db:
        if not duplicate_sync_project_lock(db, project_id):
            raise ProjectBusy(f"A sync is already running for project {project_id}.")
        with db:
            if create:
                ensure_mock_project(db, project)
            elif not get_project_link(db, project_id):
                raise ProjectNotFound(f"Project {project_id} has no sync configuration.")
            claim_project_sync(db, project_id, source)
        try:
            with db:
                service = _SyncService(project_id, db, jira.field_ids)
                result = service.sync(issues, project["name"])
                finish_project_sync(db, project_id, "completed")
        except Exception as error:
            log.exception("Mock Jira sync failed for project %s", project_id)
            with db:
                finish_project_sync(db, project_id, "failed")
            if isinstance(error, SyncError):
                raise
            raise SyncError(f"Could not sync mock Jira project {project_id}.") from error
        return result


def sync_all(source="api-all"):
    """Attempt every project in one fixture snapshot and report each outcome."""
    jira = MockJira()
    results = {}
    errors = {}
    for project in jira.projects():
        project_id = int(project["id"])
        try:
            results[project_id] = sync_project(project_id, source, jira)
        except SyncError as error:
            errors[project_id] = str(error)
    return results, errors
