"""Database lookup and helpers"""

import hashlib
import json
from datetime import date

from psycopg2.extensions import connection as PGConnection
from psycopg2.extensions import cursor as PsycopgCursor
from psycopg2.extras import RealDictCursor


def hash_refresh_token(token: str) -> str:
    """hash refresh tokens
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_user_by_id(user_id: int, conn: PGConnection):
    """Return a user row by numeric ID."""
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM users WHERE id = %s;",
        (user_id,),
    )
    return cursor.fetchone()


def get_user_by_username(username: str, conn: PGConnection):
    """Return a user row by username."""
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM users WHERE username = %s;",
        (username,),
    )
    return cursor.fetchone()


def get_user_by_email(email: str, conn):
    """Return a user row by email address."""
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE email = %s;", (email,))
    return cursor.fetchone()


def get_all_users(conn):
    """Return all users with the columns used by the app."""
    cursor = conn.cursor()
    cursor.execute("SELECT id, email, username, users_admin FROM users;")
    return cursor.fetchall()


def create_user(
    conn,
    email: str,
    username: str,
    hashed_password: str,
    is_admin: bool = True,
):
    """Create a user account."""
    with conn.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO users (email, username, hashed_password, users_admin)
            VALUES (%s, %s, %s, %s)
            """,
            (email, username, hashed_password, is_admin),
        )
    conn.commit()


def update_user_password(
    conn, user_id: int, hashed_password: str, commit: bool = True
):
    """Replace a user's password hash."""
    with conn.cursor() as cursor:
        cursor.execute(
            "UPDATE users SET hashed_password = %s WHERE id = %s",
            (hashed_password, user_id),
        )
    if commit:
        conn.commit()


def update_username(conn, user_id: int, username: str):
    """Replace a user's username."""
    with conn.cursor() as cursor:
        cursor.execute(
            "UPDATE users SET username = %s WHERE id = %s",
            (username, user_id),
        )
    conn.commit()


def update_user_admin_fields(user_id: int, fields: dict, conn):
    """Update the allow-listed user administration fields."""
    allowed = {"email", "username", "users_admin"}
    updates = {key: value for key, value in fields.items() if key in allowed}
    if not updates:
        return

    assignments = ", ".join(f"{key} = %s" for key in updates)
    values = list(updates.values()) + [user_id]
    with conn.cursor() as cursor:
        cursor.execute(
            f"UPDATE users SET {assignments} WHERE id = %s;",
            values,
        )
    conn.commit()


def delete_user_by_id(user_id: int, conn):
    """Delete a user and related authentication records."""
    with conn.cursor() as cursor:
        cursor.execute("SELECT email FROM users WHERE id = %s;", (user_id,))
        row = cursor.fetchone()
        email = row["email"] if row else None
        cursor.execute(
            "DELETE FROM password_reset_tokens WHERE user_id = %s;", (user_id,)
        )
        cursor.execute(
            "DELETE FROM refresh_tokens WHERE user_id = %s;", (user_id,))
        if email:
            cursor.execute(
                "DELETE FROM password_reset_requests WHERE email = %s;", (
                    email,)
            )
        cursor.execute("DELETE FROM users WHERE id = %s;", (user_id,))
    conn.commit()


def delete_user_by_email(email: str, conn):
    """Delete a user and related authentication records by email."""
    with conn.cursor() as cursor:
        cursor.execute("SELECT id FROM users WHERE email = %s;", (email,))
        row = cursor.fetchone()
        user_id = row["id"] if row else None
        if user_id:
            cursor.execute(
                "DELETE FROM password_reset_tokens WHERE user_id = %s;", (
                    user_id,)
            )
            cursor.execute(
                "DELETE FROM refresh_tokens WHERE user_id = %s;", (user_id,))
        cursor.execute(
            "DELETE FROM password_reset_requests WHERE email = %s;", (email,)
        )
        cursor.execute("DELETE FROM users WHERE email = %s;", (email,))
    conn.commit()


def get_task_status_for_project(
    database_connection: PGConnection,
    project_id: int,
    jira_issue_id: str,
):
    """Return the stored status for one Jira issue in a project."""
    with database_connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT status
            FROM task_mapping
            WHERE project_id = %s
              AND jira_issue_id = %s;
            """,
            (project_id, jira_issue_id),
        )
        return cursor.fetchone()


def record_task_completion(
    database_connection: PGConnection,
    project_id: int,
    project_name: str,
    jira_issue_id: str,
    occurred_at=None,
):
    """Record a task-completion transition."""
    with database_connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO task_completion_history (
                project_id, project_name, jira_issue_id, completed_at
            )
            SELECT %s, %s, %s, COALESCE(%s::timestamptz, CURRENT_TIMESTAMP)
            WHERE NOT EXISTS (
                SELECT 1 FROM task_completion_history
                WHERE project_id = %s AND jira_issue_id = %s AND completed_at = %s
            );
            """,
            (project_id, project_name, jira_issue_id, occurred_at,
             project_id, jira_issue_id, occurred_at),
        )


def record_task_blocked(
    database_connection: PGConnection,
    project_id: int,
    project_name: str,
    jira_issue_id: str,
    occurred_at=None,
):
    """Record a task-blocked transition."""
    with database_connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO task_blocked_history (
                project_id, project_name, jira_issue_id, blocked_at
            )
            SELECT %s, %s, %s, COALESCE(%s::timestamptz, CURRENT_TIMESTAMP)
            WHERE NOT EXISTS (
                SELECT 1 FROM task_blocked_history
                WHERE project_id = %s AND jira_issue_id = %s AND blocked_at = %s
            );
            """,
            (project_id, project_name, jira_issue_id, occurred_at,
             project_id, jira_issue_id, occurred_at),
        )


def upsert_task_mapping(
    database_connection: PGConnection,
    project_id: int,
    mapping_data: dict,
):
    """Insert or update one normalized Jira task mapping."""
    normalized = mapping_data["normalized"]
    snapshot = mapping_data["snapshot"]
    raw_issue = mapping_data["raw_issue"]
    checksum = mapping_data["checksum"]
    previous_percentage_complete = mapping_data.get(
        "previous_percentage_complete"
    )
    values = (
        project_id,
        normalized["id"],
        (normalized.get("parent") or {}).get("id"),
        normalized["name"],
        normalized["key"],
        normalized["start_date"],
        normalized["end_date"],
        normalized["actual_start"],
        normalized["actual_end"],
        normalized["actual_duration"],
        normalized["planned_start"],
        normalized["planned_duration"],
        normalized["planned_end"],
        normalized.get("baseline_start"),
        normalized.get("baseline_end"),
        normalized["percentage_complete"],
        previous_percentage_complete,
        normalized["timeestimate"],
        normalized["effort_hours"],
        normalized["status"],
        normalized["priority"],
        normalized["issue_type"],
        normalized["story_points"],
        normalized["assignee_acc_id"],
        normalized["assignee_name"],
        normalized["assignee_email"],
        normalized["team"],
        json.dumps(snapshot, default=str),
        checksum,
        json.dumps(raw_issue, default=str),
    )
    with database_connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            INSERT INTO task_mapping (
                project_id, jira_issue_id, parent_issue_id,
                name, issue_key, start_date, end_date,
                actual_start, actual_end, actual_duration, planned_start,
                planned_duration, planned_end, baseline_start, baseline_end,
                percentage_complete, last_percentage_complete, timeestimate,
                effort_hours, status, priority, issue_type, story_points,
                assignee_acc_id, assignee_name, assignee_email, team, jira_snapshot,
                checksum, raw_json, first_seen_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s,
                    CURRENT_TIMESTAMP)
            ON CONFLICT (project_id, jira_issue_id) DO UPDATE SET
                parent_issue_id = EXCLUDED.parent_issue_id,
                name = EXCLUDED.name,
                issue_key = EXCLUDED.issue_key,
                start_date = EXCLUDED.start_date,
                end_date = EXCLUDED.end_date,
                actual_start = EXCLUDED.actual_start,
                actual_end = EXCLUDED.actual_end,
                actual_duration = EXCLUDED.actual_duration,
                planned_start = EXCLUDED.planned_start,
                planned_duration = EXCLUDED.planned_duration,
                planned_end = EXCLUDED.planned_end,
                baseline_start = COALESCE(
                task_mapping.baseline_start, EXCLUDED.baseline_start
                ),
                baseline_end = COALESCE(
                task_mapping.baseline_end, EXCLUDED.baseline_end
                ),
                percentage_complete = EXCLUDED.percentage_complete,
                last_percentage_complete = EXCLUDED.last_percentage_complete,
                timeestimate = EXCLUDED.timeestimate,
                effort_hours = EXCLUDED.effort_hours,
                status = EXCLUDED.status,
                priority = EXCLUDED.priority,
                issue_type = EXCLUDED.issue_type,
                story_points = EXCLUDED.story_points,
                assignee_acc_id = EXCLUDED.assignee_acc_id,
                assignee_name = EXCLUDED.assignee_name,
                assignee_email = EXCLUDED.assignee_email,
                team = EXCLUDED.team,
                jira_snapshot = EXCLUDED.jira_snapshot,
                checksum = EXCLUDED.checksum,
                raw_json = EXCLUDED.raw_json,
                first_seen_at = COALESCE(
                    task_mapping.first_seen_at, EXCLUDED.first_seen_at
                )
            RETURNING id;
            """,
            values,
        )
        return cursor.fetchone()


def get_task_additions_by_date(
    database_connection: PGConnection,
    project_id: int,
    amt_of_days_before_today: int,
    first_sync_time=None,
):
    """Return tasks first seen in a project, grouped by calendar date."""
    with database_connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT first_seen_at::date AS scope_date, COUNT(*) AS tasks_added
            FROM task_mapping
            WHERE project_id = %s
              AND first_seen_at IS NOT NULL
              AND first_seen_at >= CURRENT_DATE
                    - (%s * INTERVAL '1 day')
              AND first_seen_at < CURRENT_DATE + INTERVAL '1 day'
              AND (%s IS NULL OR first_seen_at > %s)
            GROUP BY first_seen_at::date
            ORDER BY scope_date;
            """,
            (
                project_id,
                amt_of_days_before_today,
                first_sync_time,
                first_sync_time,
            ),
        )
        return cursor.fetchall()


def get_task_additions_between_dates(
    database_connection: PGConnection,
    project_ids,
    start_date,
    end_date,
):
    """Return task IDs first seen in the inclusive reporting date range."""
    if not project_ids:
        return []
    with database_connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT project_id AS project_id,
                   id AS task_id,
                   name AS task_name,
                   first_seen_at
            FROM task_mapping
            WHERE project_id = ANY(%s)
              AND first_seen_at IS NOT NULL
              AND first_seen_at::date >= %s
              AND first_seen_at::date <= %s
            ORDER BY project_id, first_seen_at,
                     id;
            """,
            (project_ids, start_date, end_date),
        )
        return cursor.fetchall()


def get_first_project_sync_time(
    database_connection: PGConnection,
    project_id: int,
):
    """Return the first persisted sync timestamp for a project."""
    with database_connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT MIN(sync_time) AS first_sync_time
            FROM history
            WHERE project_id = %s;
            """,
            (project_id,),
        )
        row = cursor.fetchone()
        return row["first_sync_time"] if row else None


def get_completed_leaf_task_weight_rows(
    connection: PGConnection,
    project_id: int,
):
    """Return completed leaf-task fields used by the weight calculation."""
    with connection.cursor(cursor_factory=PsycopgCursor) as cursor:
        cursor.execute(
            """
            SELECT
                id AS task_id,
                name AS task_name,
                story_points,
                start_date,
                end_date,
                timeestimate
            FROM task_mapping
            WHERE project_id = %s
              AND has_children IS FALSE
              AND LOWER(TRIM(status)) IN (
                  'completed', 'done', 'closed', 'deployed'
              )
            ORDER BY id;
            """,
            (project_id,),
        )
        return cursor.fetchall()


def update_task_mapping_metadata(
    database_connection: PGConnection,
    project_id: int,
    jira_issue_id: str,
    metadata: dict,
):
    """Persist calculated hierarchy metadata for one task mapping."""
    with database_connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE task_mapping
            SET has_children = %s,
                number_of_parent_hierarchy = %s,
                has_not_doing_parent = %s
            WHERE project_id = %s
              AND jira_issue_id = %s;
            """,
            (
                metadata["has_children"],
                metadata["parent_depth"],
                metadata["has_not_doing_parent"],
                project_id,
                jira_issue_id,
            ),
        )


def reconcile_task_predecessors(
    database_connection: PGConnection,
    desired_by_task_id: dict[int, set[int]],
):
    """Make task predecessor rows match the desired mapping relationships."""
    with database_connection.cursor() as cursor:
        for (
            task_mapping_id,
            predecessor_mapping_ids,
        ) in desired_by_task_id.items():
            if predecessor_mapping_ids:
                cursor.execute(
                    """
                    DELETE FROM task_predecessors
                    WHERE task_mapping_id = %s
                      AND NOT (predecessor_task_mapping_id = ANY(%s));
                    """,
                    (task_mapping_id, list(predecessor_mapping_ids)),
                )
            else:
                cursor.execute(
                    "DELETE FROM task_predecessors "
                    "WHERE task_mapping_id = %s;",
                    (task_mapping_id,),
                )
            for predecessor_mapping_id in predecessor_mapping_ids:
                cursor.execute(
                    """
                    INSERT INTO task_predecessors (
                        task_mapping_id, predecessor_task_mapping_id,
                        dependency_type, lag
                    )
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (task_mapping_id, predecessor_task_mapping_id)
                    DO NOTHING;
                    """,
                    (task_mapping_id, predecessor_mapping_id, "FS", 0),
                )


def get_task_mappings(
    database_connection: PGConnection,
    project_id: int,
):
    """Return all task mappings for a project."""
    with database_connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT *
            FROM task_mapping
            WHERE project_id = %s;
            """,
            (project_id,),
        )
        return cursor.fetchall()


def update_previous_task_progress(
    database_connection: PGConnection,
    project_id: int,
    progress_by_issue: dict[str, float | None],
):
    """Persist effective progress before the next sync updates mappings."""
    with database_connection.cursor() as cursor:
        for jira_issue_id, progress in progress_by_issue.items():
            cursor.execute(
                """
                UPDATE task_mapping
                SET last_percentage_complete = %s
                WHERE project_id = %s
                  AND jira_issue_id = %s;
                """,
                (progress, project_id, jira_issue_id),
            )


def delete_missing_task_mappings(
    database_connection: PGConnection,
    project_id: int,
    current_issue_ids: set[str],
):
    """Delete mappings for Jira issues absent from the current fetch."""
    with database_connection.cursor() as cursor:
        if current_issue_ids:
            cursor.execute(
                """
                DELETE FROM task_mapping
                WHERE project_id = %s
                  AND NOT (jira_issue_id = ANY(%s));
                """,
                (project_id, [int(issue_id)
                 for issue_id in current_issue_ids]),
            )
        else:
            cursor.execute(
                "DELETE FROM task_mapping WHERE project_id = %s;",
                (project_id,),
            )


def get_project_task_counts(
    database_connection: PGConnection,
    project_id: int,
):
    """Return normalized counts for active leaf task rows."""
    with database_connection.cursor() as cursor:
        cursor.execute(
            """
            WITH RECURSIVE project_tasks AS (
                SELECT tm.*
                FROM task_mapping tm
                WHERE tm.project_id = %s
            ), task_hierarchy AS (
                SELECT
                    pt.jira_issue_id,
                    pt.parent_issue_id, pt.has_not_doing_parent,
                    CASE
                        WHEN pt.has_not_doing_parent
                          OR LOWER(TRIM(COALESCE(pt.status, ''))) IN
                             ('not doing', 'cancelled', 'canceled')
                            THEN 'inactive'
                        WHEN LOWER(TRIM(COALESCE(pt.status, ''))) IN
                             ('completed', 'done', 'closed', 'deployed')
                            THEN 'completed'
                        WHEN LOWER(TRIM(COALESCE(pt.status, ''))) IN
                             ('dev in progress', 'uat testing', 'in progress')
                            THEN 'in_progress'
                        WHEN LOWER(TRIM(COALESCE(pt.status, ''))) IN
                             ('blocked', 'backlogged', 'on hold', 'paused', 'idle')
                            THEN 'blocked'
                        WHEN LOWER(TRIM(COALESCE(pt.status, ''))) IN
                             ('open', 'not started', 'to do')
                            THEN 'open'
                        ELSE LOWER(TRIM(COALESCE(pt.status, '')))
                    END AS effective_status
                FROM project_tasks pt
                WHERE pt.parent_issue_id IS NULL
                   OR NOT EXISTS (
                       SELECT 1 FROM project_tasks parent
                       WHERE parent.jira_issue_id = pt.parent_issue_id
                   )
                UNION ALL
                SELECT
                    child.jira_issue_id,
                    child.parent_issue_id, child.has_not_doing_parent,
                    CASE
                        WHEN hierarchy.effective_status = 'inactive'
                          OR child.has_not_doing_parent
                          OR LOWER(TRIM(COALESCE(child.status, ''))) IN
                             ('not doing', 'cancelled', 'canceled')
                            THEN 'inactive'
                        WHEN hierarchy.effective_status = 'completed'
                          OR LOWER(TRIM(COALESCE(child.status, ''))) IN
                             ('completed', 'done', 'closed', 'deployed')
                            THEN 'completed'
                        WHEN LOWER(TRIM(COALESCE(child.status, ''))) IN
                             ('dev in progress', 'uat testing', 'in progress')
                            THEN 'in_progress'
                        WHEN LOWER(TRIM(COALESCE(child.status, ''))) IN
                             ('blocked', 'backlogged', 'on hold',
                             'paused', 'idle')
                            THEN 'blocked'
                        WHEN LOWER(TRIM(COALESCE(child.status, ''))) IN
                             ('open', 'not started', 'to do')
                            THEN 'open'
                        ELSE LOWER(TRIM(COALESCE(child.status, '')))
                    END AS effective_status
                FROM project_tasks child
                JOIN task_hierarchy hierarchy
                  ON hierarchy.jira_issue_id = child.parent_issue_id
            ), leaf_tasks AS (
                SELECT hierarchy.*
                FROM task_hierarchy hierarchy
                WHERE NOT EXISTS (
                      SELECT 1 FROM project_tasks child
                      WHERE child.parent_issue_id = hierarchy.jira_issue_id
                  )
            )
            SELECT
                COUNT(*) FILTER (
                    WHERE effective_status = 'completed'
                ) AS completed_tasks,
                COUNT(*) FILTER (
                    WHERE effective_status = 'in_progress'
                ) AS in_progress_tasks,
                COUNT(*) FILTER (
                    WHERE effective_status = 'blocked'
                ) AS blocked_tasks,
                COUNT(*) FILTER (
                    WHERE effective_status = 'open'
                ) AS open_tasks,
                COUNT(*) FILTER (
                    WHERE effective_status IN
                          ('completed', 'in_progress', 'blocked', 'open')
                ) AS total_tasks
            FROM leaf_tasks;
            """,
            (project_id,),
        )
        row = cursor.fetchone()
    return {
        "completed": row["completed_tasks"] or 0,
        "in_progress": row["in_progress_tasks"] or 0,
        "blocked": row["blocked_tasks"] or 0,
        "open": row["open_tasks"] or 0,
        "total": row["total_tasks"] or 0,
    }


def update_project_progress_and_history(
    database_connection: PGConnection,
    project_id: int,
    project_name: str,
    progress: float,
    total_estimate_id: int | None,
    average_duration,
):
    """Persist project progress and a history snapshot."""
    with database_connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE project_link
            SET last_total_progress = current_total_progress,
                current_total_progress = %s,
                total_estimate_id = %s,
                last_synced = CURRENT_TIMESTAMP AT TIME ZONE 'UTC'
            WHERE project_id = %s;
            """,
            (progress, total_estimate_id, project_id),
        )
        task_counts = get_project_task_counts(
            database_connection, project_id
        )
        completed_tasks = task_counts["completed"]
        total_tasks = task_counts["total"]

        cursor.execute(
            """
            SELECT CASE WHEN EXISTS (
                SELECT 1
                FROM history
                WHERE project_id = %s
            ) THEN (
                SELECT COUNT(*)
                FROM task_mapping tm
                WHERE tm.project_id = %s
                  AND tm.has_children IS FALSE
                  AND tm.first_seen_at > (
                      SELECT sync_time
                      FROM history
                      WHERE project_id = %s
                      ORDER BY id DESC
                      LIMIT 1
                  )
                  AND tm.first_seen_at <= CURRENT_TIMESTAMP
            ) ELSE 0 END AS tasks_added;
            """,
            (
                project_id,
                project_id,
                project_id,
            ),
        )
        tasks_added_row = cursor.fetchone()
        tasks_added = tasks_added_row["tasks_added"]
        snapshot_counts = json.dumps({
            "completed_tasks": int(completed_tasks or 0),
            "total_tasks": int(total_tasks or 0),
            "tasks_added": int(tasks_added or 0),
        })

        cursor.execute(
            """
            INSERT INTO history (
                project_id, project_name, percent_complete,
                average_duration, last_percent_complete,
                last_average_duration, snapshot_counts, sync_time
            )
            VALUES (
                %s, %s, %s, %s,
                (
                    SELECT percent_complete
                    FROM history
                    WHERE project_id = %s
                    ORDER BY id DESC
                    LIMIT 1
                ),
                (
                    SELECT average_duration
                    FROM history
                    WHERE project_id = %s
                    ORDER BY id DESC
                    LIMIT 1
                ),
                %s::jsonb,
                CURRENT_TIMESTAMP
            );
            """,
            (
                project_id,
                project_name,
                progress,
                average_duration,
                project_id,
                project_id,
                snapshot_counts,
            ),
        )


# Prevents two sync jobs from processing a sync
# for the same project at the same time. The UI keeps
# the sync button in a loading status until the sync is done.
# This is an extra measure to prevent duplicate syncs at the database level.
def duplicate_sync_project_lock(
    database_connection: PGConnection,
    lock_key: int,
) -> bool:
    """Try to acquire the per-project duplicate-sync lock."""
    with database_connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s);", (lock_key,))
        row = cursor.fetchone()
    value = next(iter(row.values())) if isinstance(row, dict) else row[0]
    return bool(value)


def release_duplicate_sync_project_lock(
    database_connection: PGConnection,
    lock_key: int,
):
    """Release the per-project duplicate-sync lock."""
    with database_connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_unlock(%s);", (lock_key,))


def cleanup_expired_refresh_tokens(connection: PGConnection):
    """Delete refresh tokens that can no longer be used."""
    with connection.cursor() as cursor:
        cursor.execute(
            "DELETE FROM refresh_tokens WHERE expires_at < CURRENT_TIMESTAMP;"
        )
    connection.commit()


def consume_rate_limit(
    connection: PGConnection,
    scope: str,
    identifier: str,
    limit: int,
    window_seconds: int = 900,
) -> tuple[bool, int]:
    """Atomically count a login attempt and return allowance/retry time."""
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            INSERT INTO login_rate_limits (
                scope, identifier, attempts, expires_at
            )
            VALUES (
                %s, %s, 1,
                CURRENT_TIMESTAMP + (%s * INTERVAL '1 second')
            )
            ON CONFLICT (scope, identifier) DO UPDATE SET
                attempts = CASE
                    WHEN login_rate_limits.expires_at <= CURRENT_TIMESTAMP
                    THEN 1
                    ELSE login_rate_limits.attempts + 1
                END,
                expires_at = CASE
                    WHEN login_rate_limits.expires_at <= CURRENT_TIMESTAMP
                    THEN EXCLUDED.expires_at
                    ELSE login_rate_limits.expires_at
                END
            RETURNING
                attempts,
                GREATEST(
                    1,
                    CEIL(EXTRACT(
                        EPOCH FROM (expires_at - CURRENT_TIMESTAMP)
                    ))
                )::INTEGER AS retry_after;
            """,
            (scope, identifier, window_seconds),
        )
        row = cursor.fetchone()
    connection.commit()
    return row["attempts"] <= limit, row["retry_after"]


def cleanup_password_reset_tokens(connection: PGConnection):
    """Delete used or expired password-reset tokens."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            DELETE FROM password_reset_tokens
            WHERE used = TRUE
               OR expires_at <= (
                   CURRENT_TIMESTAMP AT TIME ZONE 'America/New_York'
               );
            """
        )
    connection.commit()


def create_refresh_token(
    connection: PGConnection,
    user_id: int,
    token: str,
    expires_at,
    commit: bool = True,
):
    """Persist only a hash of a refresh token."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO refresh_tokens (user_id, token, expires_at)
            VALUES (%s, %s, %s);
            """,
            (user_id, hash_refresh_token(token), expires_at),
        )
    if commit:
        connection.commit()


def get_refresh_token(connection: PGConnection, token: str):
    """Return an active refresh token row for a raw client token."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT * FROM refresh_tokens
            WHERE token = %s AND revoked = FALSE
              AND expires_at > CURRENT_TIMESTAMP
            FOR UPDATE;
            """,
            (hash_refresh_token(token),),
        )
        return cursor.fetchone()


def revoke_refresh_token(
    connection: PGConnection,
    token_id: int,
    commit: bool = True,
):
    """Revoke a refresh token by ID."""
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE refresh_tokens SET revoked = TRUE WHERE id = %s;",
            (token_id,),
        )
    if commit:
        connection.commit()


def create_password_reset_records(
    connection: PGConnection,
    user_id: int,
    reset_data: dict,
):
    """Persist a password-reset token and request history row."""
    token = reset_data["token"]
    expires_at = reset_data["expires_at"]
    email = reset_data["email"]
    requested_at = reset_data["requested_at"]
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO password_reset_tokens (user_id, token, expires_at)
            VALUES (%s, %s, %s);
            """,
            (user_id, token, expires_at),
        )
        cursor.execute(
            """
            INSERT INTO password_reset_requests (email, requested_at)
            VALUES (%s, %s);
            """,
            (email, requested_at),
        )
    connection.commit()


def consume_password_reset_token(connection: PGConnection, token_hash: str):
    """Claim an unused reset token in the caller's transaction."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE password_reset_tokens
            SET used = TRUE
            WHERE token = %s AND used = FALSE
            RETURNING user_id, expires_at;
            """,
            (token_hash,),
        )
        return cursor.fetchone()


def get_project_links(connection: PGConnection):
    """Return all configured project links."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT * FROM project_link;")
        return cursor.fetchall()


def claim_project_sync(
        connection: PGConnection,
        project_id: int,
        sync_source: str
):
    """Mark a project as running while its advisory lock is held."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE project_link
            SET sync_status = 'running',
                sync_source = %s,
                sync_started_at = CURRENT_TIMESTAMP AT TIME ZONE 'UTC',
                sync_finished_at = NULL,
                sync_heartbeat_at = CURRENT_TIMESTAMP AT TIME ZONE 'UTC'
            WHERE project_id = %s
            """,
            (sync_source, project_id),
        )


def finish_project_sync(
        connection: PGConnection,
        project_id: int,
        status: str
):
    """Store the terminal state of a project sync run."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE project_link
            SET sync_status = %s,
                sync_finished_at = CURRENT_TIMESTAMP AT TIME ZONE 'UTC',
                sync_heartbeat_at = CURRENT_TIMESTAMP AT TIME ZONE 'UTC'
            WHERE project_id = %s;
            """,
            (status, project_id),
        )


def get_sync_times(connection: PGConnection):
    """Return all configured project sync times."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT * FROM sync_time;")
        return cursor.fetchall()


def get_project_link(connection: PGConnection, project_id: int):
    """Return a project link by project ID."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT * FROM project_link WHERE project_id = %s;",
            (project_id,),
        )
        return cursor.fetchone()


def get_project_link_by_jira_project_key(
    connection: PGConnection,
    jira_project_key: str,
):
    """Return a project link by Jira project key."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT * FROM project_link WHERE jira_project_key = %s;",
            (jira_project_key,),
        )
        return cursor.fetchone()


def get_project_link_by_id(connection: PGConnection, project_config_id: int):
    """Return the project ID associated with a project-link row."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT project_id
            FROM project_link
            WHERE id = %s;
            """,
            (project_config_id,),
        )
        return cursor.fetchone()


def get_sync_time(connection: PGConnection, project_id: int):
    """Return sync-time configuration for a project."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT * FROM sync_time
            WHERE sync_project_id = %s;
            """,
            (project_id,),
        )
        return cursor.fetchone()


def get_project_ids(connection: PGConnection):
    """Return all configured project IDs."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT project_id FROM project_link;")
        return cursor.fetchall()


def get_project_assignees(connection: PGConnection):
    """Return distinct synced assignee names grouped by project."""
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT project_id, assignee_name
            FROM task_mapping
            WHERE assignee_name IS NOT NULL
              AND BTRIM(assignee_name) <> ''
            GROUP BY project_id, assignee_name
            ORDER BY project_id, assignee_name;
            """
        )
        assignees_by_project = {}
        for row in cursor.fetchall():
            assignees_by_project.setdefault(
                int(row["project_id"]), []
            ).append(row["assignee_name"])
        return assignees_by_project


def get_project_start_dates(connection: PGConnection):
    """Return the earliest task start date grouped by project."""
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT project_id,
                   MIN(NULLIF(BTRIM(start_date), '')) AS project_start_date
            FROM task_mapping
            WHERE start_date IS NOT NULL
              AND BTRIM(start_date) <> ''
            GROUP BY project_id;
            """
        )
        return {
            int(row["project_id"]): row["project_start_date"]
            for row in cursor.fetchall()
        }


def get_total_estimate_project_ids(connection: PGConnection):
    """Return IDs in the total-estimate tracking list."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT project_id FROM total_project_estimate_list;"
        )
        return cursor.fetchall()


def get_project_config_additions_between_dates(
    connection: PGConnection,
    start_date,
    end_date,
):
    """Return tracked projects added between two inclusive dates."""
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT project_link.created_at::date AS scope_date,
                   project_link.project_id AS project_id
            FROM total_project_estimate_list
            JOIN project_link
              ON project_link.project_id =
                 total_project_estimate_list.project_id
            WHERE project_link.created_at IS NOT NULL
              AND project_link.created_at::date >= %s
              AND project_link.created_at::date <= %s
            ORDER BY scope_date, project_id;
            """,
            (start_date, end_date),
        )
        return [
            {
                "date": row["scope_date"].isoformat(),
                "project_id": int(row["project_id"]),
            }
            for row in cursor.fetchall()
        ]


CAPACITY_COLUMNS = """
    id,
    person_id,
    person_name,
    period_start::date AS period_start,
    period_end::date AS period_end,
    scheduled_hours,
    time_off_hours,
    scheduled_hours - time_off_hours AS available_hours
"""


def get_team_capacity_records(
    connection: PGConnection,
    period_start: date,
    period_end: date,
):
    """Return capacity records fully contained in a requested period."""
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            f"""
            SELECT {CAPACITY_COLUMNS}
            FROM team_capacity
            WHERE period_start >= %s
              AND period_end < (%s::date + INTERVAL '1 day')
            ORDER BY person_id, period_start;
            """,
            (period_start, period_end),
        )
        return [dict(row) for row in cursor.fetchall()]


def get_team_capacity_people(connection: PGConnection):
    """Return the latest stored record for each person."""
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            f"""
            SELECT DISTINCT ON (person_id) {CAPACITY_COLUMNS}
            FROM team_capacity
            ORDER BY person_id, period_start DESC, id DESC;
            """
        )
        return [dict(row) for row in cursor.fetchall()]


def get_team_capacity_people_for_period(
    connection: PGConnection,
    period_start: date,
    period_end: date,
):
    """Return stored capacity rows for one exact planning period."""
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            f"""
            SELECT {CAPACITY_COLUMNS}
            FROM team_capacity
            WHERE period_start = %s
              AND period_end = %s
            ORDER BY person_id;
            """,
            (period_start, period_end),
        )
        return [dict(row) for row in cursor.fetchall()]


def get_planned_effort_hours(
    connection: PGConnection,
    period_start: date,
    period_end: date,
):
    """Return planned effort overlapping a requested calendar period."""
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT COALESCE(SUM(effort_hours), 0) AS planned_effort_hours
            FROM task_mapping
            WHERE effort_hours IS NOT NULL
              AND start_date IS NOT NULL
              AND start_date::date <= %s
              AND (end_date IS NULL OR end_date::date >= %s);
            """,
            (period_end, period_start),
        )
        return int(cursor.fetchone()["planned_effort_hours"])


def create_team_capacity_record(
    connection: PGConnection,
    person_id: int,
    person_name: str,
    period_start: date,
    period_end: date,
    scheduled_hours: int,
    time_off_hours: int,
):
    """Insert and return one team-capacity record."""
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                f"""
                INSERT INTO team_capacity (
                    person_id, person_name, period_start, period_end,
                    scheduled_hours, time_off_hours
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING {CAPACITY_COLUMNS};
                """,
                (
                    person_id,
                    person_name,
                    period_start,
                    period_end,
                    scheduled_hours,
                    time_off_hours,
                ),
            )
            record = dict(cursor.fetchone())
        connection.commit()
        return record
    except Exception:
        connection.rollback()
        raise


def update_team_capacity_record(
    connection: PGConnection,
    person_id: int,
    person_name: str,
    period_start: date,
    period_end: date,
    scheduled_hours: int,
    time_off_hours: int,
):
    """Update and return one team-capacity record, if it exists."""
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                f"""
                UPDATE team_capacity
                SET person_name = %s,
                    period_end = %s,
                    scheduled_hours = %s,
                    time_off_hours = %s
                WHERE person_id = %s
                  AND period_start = %s
                RETURNING {CAPACITY_COLUMNS};
                """,
                (
                    person_name,
                    period_end,
                    scheduled_hours,
                    time_off_hours,
                    person_id,
                    period_start,
                ),
            )
            row = cursor.fetchone()
        connection.commit()
        return dict(row) if row else None
    except Exception:
        connection.rollback()
        raise


def get_portfolio_capacity_totals(
    connection: PGConnection,
    period_start: date,
    period_end: date,
):
    """Return capacity totals and planned effort for a requested period."""
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT
                COUNT(DISTINCT person_id) AS person_count,
                COALESCE(SUM(scheduled_hours), 0) AS scheduled_hours,
                COALESCE(SUM(time_off_hours), 0) AS time_off_hours,
                COALESCE(
                    SUM(scheduled_hours - time_off_hours), 0
                ) AS available_hours
            FROM team_capacity
            WHERE period_start >= %s
              AND period_end < (%s::date + INTERVAL '1 day');
            """,
            (period_start, period_end),
        )
        totals = dict(cursor.fetchone())

        cursor.execute(
            """
            SELECT COALESCE(SUM(effort_hours), 0) AS planned_effort_hours
            FROM task_mapping
            WHERE effort_hours IS NOT NULL
              AND start_date IS NOT NULL
              AND start_date::date <= %s
              AND (end_date IS NULL OR end_date::date >= %s);
            """,
            (period_end, period_start),
        )
        totals["planned_effort_hours"] = int(
            cursor.fetchone()["planned_effort_hours"]
        )
        return totals


def add_total_estimate_project(
    connection: PGConnection,
    project_id: int,
    total_estimate_id: int,
):
    """Add a project to the total-estimate tracking list."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO total_project_estimate_list
                (project_id, total_estimate_id)
            VALUES (%s, %s);
            """,
            (project_id, total_estimate_id),
        )
    connection.commit()


def grab_history_rows(connection: PGConnection, project_ids: list[int]):
    """Get history rows for charts."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT project_id, percent_complete,
                   snapshot_counts->>'tasks_added' AS tasks_added,
                   sync_time
            FROM history
            WHERE project_id = ANY(%s)
            ORDER BY project_id, sync_time, id
            """,
            (project_ids or [0],),
        )
        return cursor.fetchall()



def remove_total_estimate_project(
    connection: PGConnection,
    project_id: int,
):
    """Remove a project from the total-estimate tracking list."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            DELETE FROM total_project_estimate_list
            WHERE project_id::bigint = %s;
            """,
            (project_id,),
        )
    connection.commit()


def get_task_list_rows(connection: PGConnection, project_id: int):
    """Return task rows for the serialized task-list endpoint."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, jira_issue_id, issue_key, issue_type,
                   id AS task_id, parent_issue_id,
                   has_children, number_of_parent_hierarchy, name, status,
                   priority, percentage_complete, last_percentage_complete,
                   has_not_doing_parent, assignee_name, assignee_email, team,
                   start_date, end_date, timeestimate, story_points,
                   actual_start, actual_end, actual_duration,
                   planned_start, planned_end, planned_duration,
                   baseline_start, baseline_end
            FROM task_mapping
            WHERE project_id = %s
            ORDER BY number_of_parent_hierarchy ASC, id ASC;
            """,
            (project_id,),
        )
        return cursor.fetchall()


def get_task_predecessors(connection: PGConnection, project_id: int):
    """Return predecessor links for tasks in the given project."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT tp.task_mapping_id,
                   tp.predecessor_task_mapping_id,
                   predecessor.id AS task_id,
                   predecessor.name,
                   tp.dependency_type,
                   tp.lag
            FROM task_predecessors AS tp
            JOIN task_mapping AS task
                ON task.id = tp.task_mapping_id
            JOIN task_mapping AS predecessor
                ON predecessor.id = tp.predecessor_task_mapping_id
            WHERE task.project_id = %s
            ORDER BY tp.task_mapping_id, tp.id;
            """,
            (project_id,),
        )
        return cursor.fetchall()


def update_sync_times(
    connection: PGConnection,
    project_id: int,
    sync_time_one,
    sync_time_two,
):
    """Create or replace a project's two sync times."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id FROM sync_time
            WHERE sync_project_id = %s;
            """,
            (project_id,),
        )
        existing = cursor.fetchone()
        if existing is None:
            cursor.execute(
                """
                INSERT INTO sync_time (
                    sync_project_id, sync_time_one, sync_time_two
                )
                VALUES (%s, %s, %s);
                """,
                (project_id, sync_time_one, sync_time_two),
            )
        else:
            cursor.execute(
                """
                UPDATE sync_time
                SET sync_time_one = %s, sync_time_two = %s
                WHERE sync_project_id = %s;
                """,
                (sync_time_one, sync_time_two, project_id),
            )


def delete_project_configuration(
    connection: PGConnection,
    project_config_id: int,
):
    """Delete a project link and its dependent local sync data."""
    with connection.cursor() as cursor:
        cursor.execute(
            "DELETE FROM project_link WHERE id = %s;",
            (project_config_id,),
        )


def get_task_count_history(
        connection: PGConnection,
        project_id: int
):
    """Return the task count history for a specific project."""
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT sync_time, snapshot_counts
            FROM history
            WHERE project_id = %s
              AND snapshot_counts->>'total_tasks' IS NOT NULL
              AND snapshot_counts->>'completed_tasks' IS NOT NULL
            ORDER BY sync_time ASC;
            """,
            (project_id,),
        )
        return cursor.fetchall()


def get_latest_project_average_duration(
        connection: PGConnection,
        project_id: int,
):
    """Return the latest stored average duration for a project."""
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT average_duration
            FROM history
            WHERE project_id = %s
            ORDER BY sync_time DESC, id DESC
            LIMIT 1;
            """,
            (project_id,),
        )
        row = cursor.fetchone()
        return row["average_duration"] if row else None


def update_project_go_live_date(
    connection: PGConnection,
    project_id: int,
    go_live_date: date | None,
) -> dict | None:
    """Update the project's current go-live date."""
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            UPDATE project_link
            SET go_live_date = %s
            WHERE project_id = %s
            RETURNING project_id, go_live_date
            """,
            (go_live_date.isoformat() if go_live_date else None, project_id),
        )
        row = cursor.fetchone()

    return dict(row) if row is not None else None


def get_project_go_live_dates(connection: PGConnection) -> dict[int, str]:
    """Return saved go-live dates keyed by project ID."""
    with connection.cursor(cursor_factory=RealDictCursor) as cursor:
        cursor.execute(
            """
            SELECT project_id, go_live_date
            FROM project_link
            WHERE go_live_date IS NOT NULL
            """
        )
        return {
            row["project_id"]: row["go_live_date"]
            for row in cursor.fetchall()
        }
