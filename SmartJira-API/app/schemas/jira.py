"""Pydantic models for Jira router responses."""

from pydantic import BaseModel, ConfigDict, Field


class JiraProject(BaseModel):
    """Minimal Jira project representation."""

    id: str
    key: str
    name: str


class JiraProjectListResponse(BaseModel):
    """Response payload containing a list of Jira projects."""

    total: int
    projects: list[JiraProject]


class JiraStatusCategory(BaseModel):
    """Jira status category metadata."""

    id: int | None = None
    key: str | None = None
    name: str | None = None


class JiraStatus(BaseModel):
    """Jira issue status details."""

    id: str | None = None
    name: str | None = None
    statusCategory: JiraStatusCategory | None = None


class JiraPriority(BaseModel):
    """Jira issue priority details."""

    id: str | None = None
    name: str | None = None


class JiraIssueType(BaseModel):
    """Jira issue type metadata."""

    id: str | None = None
    name: str | None = None
    subtask: bool | None = None
    hierarchyLevel: int | None = None


class JiraAssignee(BaseModel):
    """Jira issue assignee details."""

    accountId: str | None = None
    emailAddress: str | None = None
    displayName: str | None = None


class JiraParentFields(BaseModel):
    """Fields returned for a parent Jira issue."""

    summary: str | None = None
    status: JiraStatus | None = None
    priority: JiraPriority | None = None
    issuetype: JiraIssueType | None = None


class JiraParent(BaseModel):
    """Parent Jira issue reference."""

    id: str | None = None
    key: str | None = None
    fields: JiraParentFields | None = None


class JiraLinkedIssueFields(BaseModel):
    """Fields returned for a linked Jira issue."""

    summary: str | None = None
    status: JiraStatus | None = None


class JiraLinkedIssue(BaseModel):
    """Linked Jira issue reference."""

    id: str | None = None
    key: str | None = None
    fields: JiraLinkedIssueFields | None = None


class JiraIssueLinkType(BaseModel):
    """Relationship metadata for a Jira issue link."""

    id: str | None = None
    name: str | None = None
    inward: str | None = None
    outward: str | None = None


class JiraIssueLink(BaseModel):
    """Link from one Jira issue to another."""

    id: str | None = None
    type: JiraIssueLinkType | None = None
    outwardIssue: JiraLinkedIssue | None = None
    inwardIssue: JiraLinkedIssue | None = None


class JiraIssueFields(BaseModel):
    """Detailed fields returned for a Jira issue."""

    model_config = ConfigDict(extra="allow")

    summary: str | None = None
    issuetype: JiraIssueType | None = None
    parent: JiraParent | None = None
    issuelinks: list[JiraIssueLink] = Field(default_factory=list)
    assignee: JiraAssignee | None = None
    priority: JiraPriority | None = None
    status: JiraStatus | None = None

class JiraIssue(BaseModel):
    """Jira issue payload."""

    id: str
    key: str
    fields: JiraIssueFields
    changelog: dict | None = None


class JiraIssuesResponse(BaseModel):
    """Response payload containing Jira issues for a project."""

    project_key: str
    total_issues: int
    issues: list[JiraIssue]
