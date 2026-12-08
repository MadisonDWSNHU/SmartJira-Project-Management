"""Schemas for mock Jira diagnostics."""

from typing import List, Optional

from pydantic import BaseModel, Field
from typing_extensions import Annotated


class DevelopmentJiraIssueResponse(BaseModel):
    """Serialized Jira issue details used by the development router."""

    jira_issue_id: str
    project_key: Optional[str] = None
    status: Optional[str] = None
    percent_complete: Optional[float] = None
    summary: Optional[str] = None
    issue_type: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    has_parent: bool
    is_parent: bool
    is_orphan: bool


class DevelopmentJiraCustomFieldResponse(BaseModel):
    """One Jira custom field used by a project."""

    project_key: str
    custom_field_name: str
    custom_field_id: str


class DevelopmentJiraCustomFieldsResponse(BaseModel):
    """Custom fields discovered for a Jira project."""

    project_key: str
    total_custom_fields: Annotated[int, Field(ge=0)]
    custom_fields: List[DevelopmentJiraCustomFieldResponse]


class DevelopmentJiraTaskCountResponse(BaseModel):
    """Task count response for a Jira project."""

    jira_project_key: str
    total_tasks: Annotated[int, Field(ge=0)]
