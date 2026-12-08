"""Expose project and task data from the local Jira fixture."""

from fastapi import Depends, HTTPException

from app.connectors.jira import MockJira
from app.schemas.jira import JiraIssue, JiraIssuesResponse, JiraProjectListResponse
from app.utils.auth import require_admin
from app.utils.router_errors import HandledAPIRouter

router = HandledAPIRouter(
    prefix="/jira", tags=["Jira"], dependencies=[Depends(require_admin)],
)


def get_mock_jira():
    """Load one fixture snapshot for the current request."""
    return MockJira()


@router.get("/projects", response_model=JiraProjectListResponse)
@router.post("/projects", response_model=JiraProjectListResponse)
def get_all_projects(jira: MockJira = Depends(get_mock_jira)):
    projects = jira.projects()
    return JiraProjectListResponse(projects=projects, total=len(projects))


@router.get("/issues", response_model=JiraIssuesResponse)
def get_all_issues(project_key: str, jira: MockJira = Depends(get_mock_jira)):
    project = jira.project(project_key)
    if project is None:
        raise HTTPException(status_code=404, detail="Mock Jira project not found.")
    issues = jira.issues(project["key"])
    return JiraIssuesResponse(project_key=project["key"], total_issues=len(issues), issues=issues)


@router.get("/projects/{project_id}/tasks", response_model=JiraIssuesResponse)
def get_project_tasks(project_id: int, jira: MockJira = Depends(get_mock_jira)):
    return get_all_issues(str(project_id), jira)


@router.get("/issues/{issue_id}", response_model=JiraIssue)
def get_issue(issue_id: str, jira: MockJira = Depends(get_mock_jira)):
    issue = jira.issue(issue_id)
    if issue is None:
        raise HTTPException(status_code=404, detail="Mock Jira issue not found.")
    return issue
