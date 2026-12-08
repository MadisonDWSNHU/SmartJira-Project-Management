"""Admin diagnostics for the mock Jira fixture."""

from fastapi import Depends, HTTPException

from app.connectors.jira import FIELD_NAMES, MockJira
from app.routers.jira import get_all_issues, get_issue, get_mock_jira
from app.schemas.development import (
    DevelopmentJiraCustomFieldsResponse,
    DevelopmentJiraIssueResponse,
    DevelopmentJiraTaskCountResponse,
)
from app.sync.helpers import normalize_jira_issue
from app.utils.auth import require_admin
from app.utils.router_errors import HandledAPIRouter

router = HandledAPIRouter(
    prefix="/development", tags=["Development"], dependencies=[Depends(require_admin)],
)


@router.get("/jira-issue/{jira_issue_id}", response_model=DevelopmentJiraIssueResponse)
def get_jira_issue_by_id(jira_issue_id: str, jira: MockJira = Depends(get_mock_jira)):
    issue = get_issue(jira_issue_id, jira)
    normalized = normalize_jira_issue(issue, jira.field_ids)
    fields = issue["fields"]
    project_key = (fields.get("project") or {}).get("key") or issue["key"].rsplit("-", 1)[0]
    has_parent = bool(normalized["parent"])
    is_parent = any(
        str((child["fields"].get("parent") or {}).get("id")) == normalized["id"]
        for child in jira.issues(project_key)
    )
    return DevelopmentJiraIssueResponse(
        jira_issue_id=normalized["id"],
        project_key=project_key,
        status=normalized["status"],
        percent_complete=normalized["percentage_complete"],
        summary=normalized["name"],
        issue_type=(normalized["issue_type"] or "").lower() or None,
        start_date=normalized["start_date"],
        end_date=normalized["end_date"],
        has_parent=has_parent,
        is_parent=is_parent,
        is_orphan=not has_parent and not is_parent,
    )


@router.get("/jira-project-custom-fields", response_model=DevelopmentJiraCustomFieldsResponse)
def get_jira_project_custom_fields(project_key: str, jira: MockJira = Depends(get_mock_jira)):
    project = jira.project(project_key)
    if project is None:
        raise HTTPException(status_code=404, detail="Mock Jira project not found.")
    field_names = {field_id: FIELD_NAMES[name] for name, field_id in jira.field_ids.items() if name in FIELD_NAMES}
    field_names.update(jira.custom_field_definitions)
    field_ids = {
        field_id
        for issue in jira.issues(project["key"])
        for field_id, value in issue["fields"].items()
        if field_id.startswith("customfield_") and value not in (None, "", [], {})
    }
    custom_fields = [
        {"project_key": project["key"], "custom_field_name": field_names.get(field_id, field_id), "custom_field_id": field_id}
        for field_id in sorted(field_ids)
    ]
    return DevelopmentJiraCustomFieldsResponse(
        project_key=project["key"], total_custom_fields=len(custom_fields), custom_fields=custom_fields,
    )


@router.get("/jira-project-task-count", response_model=DevelopmentJiraTaskCountResponse)
def get_jira_project_task_count(jira_project_key: str, jira: MockJira = Depends(get_mock_jira)):
    result = get_all_issues(jira_project_key, jira)
    return DevelopmentJiraTaskCountResponse(
        jira_project_key=result.project_key, total_tasks=result.total_issues,
    )
