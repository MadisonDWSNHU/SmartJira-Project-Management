"""End-to-end coverage for mock Jira and its PostgreSQL snapshot."""

import json
from contextlib import closing
from importlib.resources import files

from app.connectors import jira
from app.database.setup import get_connection
from app.utils.env_config import DAEMON_API_KEY


def test_mock_projects_and_task_sync(api_client, admin_headers):
    projects = api_client.get("/jira/projects", headers=admin_headers)
    assert projects.status_code == 200, projects.text
    assert {project["key"] for project in projects.json()["projects"]} == {"DEVP", "GARDEN", "LIB", "TRAIL", "MARKET", "PANTRY", "ARCHIVE"}

    issues = api_client.get("/jira/projects/10001/tasks", headers=admin_headers)
    assert issues.status_code == 200, issues.text
    assert issues.json()["total_issues"] == 92
    assert issues.json()["issues"][0]["fields"]["customfield_91003"] == "2026-08-03"

    sync = api_client.post("/sync/all", headers=admin_headers)
    assert sync.status_code == 200, sync.text
    assert sync.json()["errors"] == {}
    assert set(sync.json()["results"]) == {str(project_id) for project_id in range(10001, 10008)}

    with closing(get_connection()) as db, db.cursor() as cursor:
        cursor.execute("SELECT * FROM task_mapping WHERE issue_key = %s", ("DEVP-7",))
        task = cursor.fetchone()
        assert task["planned_start"] == "2026-08-04"
        assert task["planned_end"] == "2026-08-04"
        assert task["baseline_end"] == "2026-08-04"
        assert task["actual_start"] == "2026-08-04"
        assert task["actual_end"] == "2026-08-04"
        assert task["actual_duration"] == "1d"
        assert task["percentage_complete"] == 1
        assert task["story_points"] == 1
        assert task["team"] == "Design"
        assert task["assignee_acc_id"]
        assert task["raw_json"]["key"] == "DEVP-7"
        cursor.execute("""
            SELECT COUNT(*) AS task_count,
                   COUNT(actual_end) AS completed_count,
                   COUNT(DISTINCT issue_type) AS issue_types
            FROM task_mapping
            WHERE start_date IS NOT NULL AND end_date IS NOT NULL
              AND planned_start IS NOT NULL AND planned_duration IS NOT NULL
              AND planned_end IS NOT NULL AND baseline_start IS NOT NULL
              AND baseline_end IS NOT NULL AND team IS NOT NULL
              AND story_points IS NOT NULL AND assignee_acc_id IS NOT NULL
            GROUP BY project_id ORDER BY project_id
        """)
        project_counts = cursor.fetchall()
        assert len(project_counts) == 7
        assert all(row["task_count"] == 92 and row["issue_types"] == 5 for row in project_counts)
        assert [row["completed_count"] for row in project_counts] == [92, 77, 67, 46, 31, 11, 0]
        cursor.execute("""
            SELECT baseline_end, planned_end FROM task_mapping WHERE issue_key = 'GARDEN-7'
        """)
        assert cursor.fetchone() == {"baseline_end": "2026-09-04", "planned_end": "2026-09-08"}
        cursor.execute("""
            SELECT COUNT(*) AS links
            FROM task_predecessors AS tp
            JOIN task_mapping AS task ON task.id = tp.task_mapping_id
            WHERE task.project_id = 10001
        """)
        assert cursor.fetchone()["links"] == 47
        cursor.execute("SELECT COUNT(*) AS total FROM task_completion_history WHERE project_id = 10001")
        assert cursor.fetchone()["total"] == 92
        cursor.execute("SELECT COUNT(*) AS total FROM task_blocked_history WHERE project_id = 10002")
        assert cursor.fetchone()["total"] == 4

    repeat = api_client.post("/sync?project_id=10001", headers=admin_headers)
    assert repeat.status_code == 200, repeat.text
    assert repeat.json()["result"] == {
        "updated_tasks": 0, "skipped_tasks": 92, "deleted_tasks": 0,
    }

    with closing(get_connection()) as db, db.cursor() as cursor:
        cursor.execute("SELECT id FROM task_mapping WHERE issue_key = %s", ("DEVP-7",))
        assert cursor.fetchone()["id"] == task["id"]

    for path in ("/serialized/overview/all", "/serialized/tasks-list/10001",
                 "/serialized/project-history/10001?range=1M", "/serialized/tasks/export/csv?project_id=10001"):
        response = api_client.get(path, headers=admin_headers)
        assert response.status_code == 200, (path, response.text)

    def project_overview():
        response = api_client.get("/serialized/overview/all", headers=admin_headers)
        assert response.status_code == 200, response.text
        return next(row for row in response.json()["configured_projects"]
                    if row["project_id"] == 10001)

    project = project_overview()
    assert project["project_name"] == "Delivery Program"
    assert project["assignees"]
    assert project["project_start_date"] == "2026-08-03"
    assert project["project_health"] == "green"

    go_live_path = "/serialized/projects/10001/go-live-date"
    try:
        response = api_client.patch(
            go_live_path, headers=admin_headers, json={"go_live_date": None}
        )
        assert response.status_code == 200, response.text
        assert project_overview()["go_live_date"] is None
    finally:
        restored = api_client.patch(
            go_live_path,
            headers=admin_headers,
            json={"go_live_date": project["go_live_date"]},
        )
        assert restored.status_code == 200, restored.text

    routes = api_client.get("/openapi.json").json()["paths"]
    assert not any("smartsheet" in path.lower() for path in routes)


def test_sync_fixture_edits_and_scheduled_callback(api_client, admin_headers, tmp_path, monkeypatch):
    synced = api_client.post("/sync?project_id=10001", headers=admin_headers)
    assert synced.status_code == 200, synced.text

    config = api_client.post(
        "/sync/project-config/10001?sync_time_one=09:00", headers=admin_headers
    )
    if config.status_code == 200:
        config_id = config.json()["id"]
    else:
        assert config.status_code == 409, config.text
        configs = api_client.get("/sync/project-config/", headers=admin_headers).json()
        config_id = next(row["id"] for row in configs if row["project_id"] == 10001)
    updated_config = api_client.put(
        f"/sync/project-config/{config_id}?sync_time_one=09:30", headers=admin_headers
    )
    assert updated_config.status_code == 200, updated_config.text

    fixture = json.loads(files("testing").joinpath("mock_jira.json").read_text(encoding="utf-8"))
    fixture["issues"] = [issue for issue in fixture["issues"] if issue["key"] != "DEVP-22"]
    edited = next(issue for issue in fixture["issues"] if issue["key"] == "DEVP-7")
    edited["fields"]["customfield_91006"] = "2026-08-05"
    updated_file = tmp_path / "edited-jira.json"
    updated_file.write_text(json.dumps(fixture), encoding="utf-8")
    monkeypatch.setattr(jira, "DEFAULT_FIXTURE", updated_file)

    try:
        callback = api_client.post(
            "/sync/daemon?project_id=10001", headers={"x-api-key": DAEMON_API_KEY}
        )
        assert callback.status_code == 200, callback.text
        assert callback.json()["result"]["updated_tasks"] >= 1
        assert callback.json()["result"]["deleted_tasks"] == 1

        with closing(get_connection()) as db, db.cursor() as cursor:
            cursor.execute("""
                SELECT planned_end, baseline_end FROM task_mapping WHERE issue_key = 'DEVP-7'
            """)
            assert cursor.fetchone() == {
                "planned_end": "2026-08-05", "baseline_end": "2026-08-04",
            }
            cursor.execute("SELECT id FROM task_mapping WHERE issue_key = 'DEVP-22'")
            assert cursor.fetchone() is None
    finally:
        monkeypatch.undo()
        restored = api_client.post("/sync?project_id=10001", headers=admin_headers)
        assert restored.status_code == 200, restored.text
