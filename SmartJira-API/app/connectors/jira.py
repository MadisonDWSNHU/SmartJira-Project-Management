"""Read Jira-shaped project and issue records from a local JSON fixture."""

import json
from importlib.resources import files
from pathlib import Path

DEFAULT_FIXTURE = files("testing").joinpath("mock_jira.json")
DEFAULT_FIELD_IDS = {
    "start": "customfield_91003",
    "actual_start": "customfield_91016",
    "end": "customfield_91017",
    "target_start": "customfield_91018",
    "planned_start": "customfield_91019",
    "planned_end": "customfield_91020",
    "percent": "customfield_91005",
    "story_points": "customfield_91007",
    "team": "customfield_91021",
    "assignee": "assignee",
}
FIELD_NAMES = {
    "start": "Start Date",
    "actual_start": "Actual Start",
    "end": "Actual End",
    "target_start": "Target Start",
    "planned_start": "Planned Start",
    "planned_end": "Planned End",
    "planned_duration": "Planned Duration",
    "actual_duration": "Actual Duration",
    "actual_end": "Actual End",
    "baseline_start": "Baseline Start",
    "baseline_end": "Baseline End",
    "assignee": "Assignee",
    "percent": "Percent Complete",
    "story_points": "Story Points",
    "team": "Team",
}


class MockJira:
    """Read one consistent snapshot of the local fixture."""

    def __init__(self, path=None):
        source = Path(path) if path is not None else DEFAULT_FIXTURE
        payload = json.loads(source.read_text(encoding="utf-8-sig"))
        self.field_ids = DEFAULT_FIELD_IDS | payload.get("field_ids", {})
        self.custom_field_definitions = payload.get("customFieldDefinitions", {})
        self._projects = payload["projects"]
        self._issues_by_project = {project["key"].upper(): [] for project in self._projects}
        if (len(self._issues_by_project) != len(self._projects)
                or len({int(project["id"]) for project in self._projects}) != len(self._projects)):
            raise ValueError("Mock Jira project IDs and keys must be unique")
        self._issues = {}
        issue_keys = set()
        for issue in payload["issues"]:
            issue_id = str(int(issue["id"]))
            issue_key = issue["key"].upper()
            project_key = (issue["fields"].get("project") or {}).get("key") or issue_key.rsplit("-", 1)[0]
            if issue_id in self._issues or issue_key in issue_keys:
                raise ValueError("Mock Jira issue IDs and keys must be unique")
            if project_key.upper() not in self._issues_by_project:
                raise ValueError(f"Mock Jira issue {issue_key} has an unknown project")
            self._issues[issue_id] = issue
            issue_keys.add(issue_key)
            self._issues_by_project[project_key.upper()].append(issue)

    def projects(self):
        """Return project metadata from the fixture."""
        return self._projects

    def project(self, identifier):
        """Look up a project by numeric ID, Jira key, or display name."""
        value = str(identifier).strip().casefold()
        return next((
            project for project in self._projects
            if value in {str(project["id"]), project["key"].casefold(), project["name"].casefold()}
        ), None)

    def issues(self, project_key):
        """Return the issues belonging to a Jira project key."""
        return self._issues_by_project.get(project_key.strip().upper(), [])

    def issue(self, identifier):
        """Look up an issue by ID or Jira key."""
        return self._issues.get(identifier) or next((
            issue for issue in self._issues.values()
            if issue["key"].casefold() == identifier.casefold()
        ), None)
