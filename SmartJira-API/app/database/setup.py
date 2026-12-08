# pylint: disable=import-error
"""Database setup helpers and table creation routines."""

from contextlib import closing
import logging

import psycopg2
from psycopg2.extras import RealDictCursor

from app.utils.env_config import DB_HOST, DB_NAME, DB_PASS, DB_PORT, DB_USER

log = logging.getLogger(__name__)


def get_connection(
    host=DB_HOST,
    port=DB_PORT,
    dbname=DB_NAME,
    user=DB_USER,
    password=DB_PASS,
):
    """Return a PostgreSQL connection using the configured defaults."""
    conn = psycopg2.connect(
        host=host,
        port=port,
        dbname=dbname,
        user=user,
        password=password,
        cursor_factory=RealDictCursor,
    )
    with conn.cursor() as cursor:
        cursor.execute("SET TIME ZONE 'America/New_York';")
    return conn


def ensure_tables_exist():
    """Create any missing application tables."""
    table_creators = (
        ("users", create_users_table),
        ("refresh_tokens", create_refresh_tokens_table),
        ("project_link", create_project_link_table),
        ("sync_time", create_sync_time_table),
        ("history", create_history_table),
        ("task_completion_history", create_task_completion_history_table),
        ("task_blocked_history", create_task_blocked_history_table),
        ("total_project_estimate_list", create_total_project_estimate_list_table),
        ("task_mapping", create_task_mapping_table),
        ("task_predecessors", create_task_predecessors_table),
        ("password_reset_requests", create_password_reset_requests_table),
        ("password_reset_tokens", create_password_reset_tokens_table),
        ("login_rate_limits", create_login_rate_limits_table),
        ("team_capacity", create_team_capacity_table),
    )
    with closing(get_connection()) as conn:
        for table_name, create_table in table_creators:
            if not does_table_exist(table_name, conn):
                create_table(conn)

        ensure_task_mapping_columns(conn)


def does_table_exist(table_name, database_connection, schema="public"):
    """
    Check whether a table exists in the PostgreSQL database.
    """
    cursor = database_connection.cursor()
    cursor.execute(
        """
        SELECT 1
        FROM information_schema.tables
        WHERE table_schema = %s
          AND table_name = %s;
        """,
        (schema, table_name),
    )
    return cursor.fetchone() is not None


def create_users_table(connection):
    """Create the users table if it does not already exist."""
    cursor = connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            username TEXT UNIQUE NOT NULL,
            hashed_password TEXT NOT NULL,
            users_admin BOOLEAN NOT NULL DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    connection.commit()


def create_refresh_tokens_table(conn):
    """Create the refresh_tokens table if it does not already exist."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS refresh_tokens (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL,
            token TEXT NOT NULL UNIQUE,
            expires_at TIMESTAMP NOT NULL,
            revoked BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
    """
    )
    conn.commit()


def create_project_link_table(connection):
    """Create the project_link table if it does not already exist."""
    cursor = connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS project_link (
            id SERIAL PRIMARY KEY,
            project_id BIGINT NOT NULL,
            jira_project_key TEXT NOT NULL,
            last_synced TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            total_estimate_id BIGINT,
            last_total_progress REAL,
            current_total_progress REAL,
            created_at TIMESTAMP,
            sync_status TEXT NOT NULL DEFAULT 'idle',
            sync_source TEXT,
            sync_started_at TIMESTAMP,
            sync_finished_at TIMESTAMP,
            sync_heartbeat_at TIMESTAMP,
            go_live_date TEXT,
            UNIQUE(project_id)
        );
        """
    )
    connection.commit()
    cursor.execute(
        """
        ALTER TABLE project_link
        ADD COLUMN IF NOT EXISTS created_at TIMESTAMP;
        """
    )
    cursor.execute(
        """
        ALTER TABLE project_link
        ADD COLUMN IF NOT EXISTS sync_status TEXT NOT NULL DEFAULT 'idle',
        ADD COLUMN IF NOT EXISTS sync_source TEXT,
        ADD COLUMN IF NOT EXISTS sync_started_at TIMESTAMP,
        ADD COLUMN IF NOT EXISTS sync_finished_at TIMESTAMP,
        ADD COLUMN IF NOT EXISTS sync_heartbeat_at TIMESTAMP;
        """
    )
    connection.commit()


def create_sync_time_table(connection):
    """Create the sync_time table if it does not already exist."""
    cursor = connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS sync_time (
            id SERIAL PRIMARY KEY,
            sync_project_id BIGINT,
            sync_time_one TIME,
            sync_time_two TIME,
            CONSTRAINT fk_sync_time_project_link
                FOREIGN KEY (sync_project_id)
                REFERENCES project_link(project_id)
                ON DELETE CASCADE
        );
    """
    )
    connection.commit()


def create_task_predecessors_table(connection):
    """Create the task_predecessors table if it does not already exist."""
    cursor = connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS task_predecessors (
            id BIGSERIAL PRIMARY KEY,
            task_mapping_id BIGINT NOT NULL,
            predecessor_task_mapping_id BIGINT NOT NULL,
            dependency_type VARCHAR(10),
            lag INTEGER,

            CONSTRAINT uq_task_predecessor
                UNIQUE (
                    task_mapping_id,
                    predecessor_task_mapping_id
                ),

            CONSTRAINT fk_task_predecessors_task
                FOREIGN KEY (task_mapping_id)
                REFERENCES public.task_mapping(id)
                ON UPDATE NO ACTION
                ON DELETE CASCADE,

            CONSTRAINT fk_task_predecessors_predecessor
                FOREIGN KEY (predecessor_task_mapping_id)
                REFERENCES public.task_mapping(id)
                ON UPDATE NO ACTION
                ON DELETE CASCADE
        );
        """
    )
    connection.commit()


def create_history_table(connection):
    """Create the history table and its index if they do not exist."""
    cursor = connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS history (
            id SERIAL PRIMARY KEY,
            project_id BIGINT NOT NULL,
            percent_complete REAL NOT NULL,
            sync_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            average_duration TEXT,
            project_name TEXT,
            last_percent_complete REAL,
            last_average_duration TEXT,
            snapshot_counts JSONB NOT NULL DEFAULT '{}'::jsonb,
            CONSTRAINT fk_history_project_link
                FOREIGN KEY (project_id)
                REFERENCES project_link(project_id)
                ON DELETE CASCADE
        );
        """
    )
    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_history_sync_time
        ON history (project_id, sync_time);
        """
    )
    connection.commit()


def create_task_completion_history_table(connection):
    """Create the task-completion event history table if missing."""
    cursor = connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS task_completion_history (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            project_id BIGINT NOT NULL,
            jira_issue_id TEXT NOT NULL,
            completed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            project_name TEXT,
            CONSTRAINT fk_task_completion_history_project_link
                FOREIGN KEY (project_id)
                REFERENCES project_link(project_id)
                ON DELETE CASCADE
        );
        """
    )
    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_task_completion_project_date
        ON task_completion_history (project_id, completed_at);
        """
    )
    connection.commit()


def create_task_blocked_history_table(connection):
    """Create the blocked-task event history table if missing."""
    cursor = connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS task_blocked_history (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            project_id BIGINT NOT NULL,
            jira_issue_id TEXT NOT NULL,
            blocked_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
            project_name TEXT,
            CONSTRAINT fk_task_blocked_history_project_link
                FOREIGN KEY (project_id)
                REFERENCES project_link(project_id)
                ON DELETE CASCADE
        );
        """
    )
    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_task_blocked_project_date
        ON task_blocked_history (project_id, blocked_at);
        """
    )
    connection.commit()


def create_total_project_estimate_list_table(connection):
    """Create the total_project_estimate_list table if it does not exist."""
    cursor = connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS total_project_estimate_list (
            id SERIAL PRIMARY KEY,
            project_id BIGINT NOT NULL,
            total_estimate_id BIGINT NOT NULL,
            UNIQUE(project_id),
            CONSTRAINT fk_total_project_estimate_project_link
                FOREIGN KEY (project_id)
                REFERENCES project_link(project_id)
                ON DELETE CASCADE
        );
    """
    )
    connection.commit()


def create_task_mapping_table(database_connection):
    """Create a task_mapping table to store Jira issues."""
    cursor = database_connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS task_mapping (
            id SERIAL PRIMARY KEY,
            project_id BIGINT NOT NULL,
            jira_issue_id BIGINT NOT NULL,
            number_of_parent_hierarchy INTEGER DEFAULT 0,
            parent_issue_id BIGINT,
            has_children BOOLEAN DEFAULT FALSE,
            name TEXT,
            start_date TEXT,
            end_date TEXT,
            percentage_complete REAL DEFAULT 0,
            status TEXT,
            priority TEXT,
            timeestimate TEXT,
            has_not_doing_parent BOOLEAN DEFAULT FALSE,
            issue_type TEXT,
            story_points INT,
            assignee_acc_id TEXT,
            assignee_name TEXT,
            assignee_email TEXT,
            jira_snapshot JSONB,
            raw_json JSONB,
            checksum TEXT,
            last_percentage_complete REAL,
            first_seen_at TIMESTAMPTZ,
            effort_hours INTEGER,
            actual_start TEXT,
            actual_end TEXT,
            actual_duration TEXT,
            planned_start TEXT,
            planned_duration TEXT,
            planned_end TEXT,
            team TEXT,
            baseline_start TEXT,
            baseline_end TEXT,
            issue_key TEXT,
            CONSTRAINT fk_task_mapping_project_link
                FOREIGN KEY (project_id)
                REFERENCES project_link(project_id)
                ON DELETE CASCADE,
            CONSTRAINT task_mapping_jira_issue_key
                UNIQUE (project_id, jira_issue_id)
        );
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_task_mapping_issue_type
        ON task_mapping (project_id, issue_type);
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_task_mapping_parent_issue_id
        ON task_mapping (project_id, parent_issue_id);
    """)

    database_connection.commit()


def ensure_task_mapping_columns(database_connection):
    """Add task-mapping columns required by current application code."""
    cursor = database_connection.cursor()
    cursor.execute(
        """
        ALTER TABLE task_mapping
        ADD COLUMN IF NOT EXISTS last_percentage_complete REAL;

        ALTER TABLE task_mapping
        ADD COLUMN IF NOT EXISTS effort_hours INTEGER;

        ALTER TABLE task_mapping
        ADD COLUMN IF NOT EXISTS first_seen_at TIMESTAMPTZ;

        ALTER TABLE task_mapping
        ADD COLUMN IF NOT EXISTS actual_start TEXT,
        ADD COLUMN IF NOT EXISTS actual_end TEXT,
        ADD COLUMN IF NOT EXISTS actual_duration TEXT,
        ADD COLUMN IF NOT EXISTS planned_start TEXT,
        ADD COLUMN IF NOT EXISTS planned_duration TEXT,
        ADD COLUMN IF NOT EXISTS planned_end TEXT,
        ADD COLUMN IF NOT EXISTS team TEXT,
        ADD COLUMN IF NOT EXISTS baseline_start TEXT,
        ADD COLUMN IF NOT EXISTS baseline_end TEXT,
        ADD COLUMN IF NOT EXISTS issue_key TEXT;

        """
    )
    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_task_mapping_first_seen
        ON task_mapping (project_id, first_seen_at);
        """
    )
    database_connection.commit()


def create_password_reset_tokens_table(conn):
    """Create the password_reset_tokens table if it does not exist."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS password_reset_tokens (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL,
            token TEXT UNIQUE NOT NULL,
            expires_at TIMESTAMP NOT NULL,
            used BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        """
    )
    conn.commit()


def create_password_reset_requests_table(conn):
    """Create the password_reset_requests table if it does not exist."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS password_reset_requests (
            id SERIAL PRIMARY KEY,
            email TEXT NOT NULL,
            requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    cursor.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_reset_requests_email
        ON password_reset_requests (email, requested_at);
        """
    )
    conn.commit()


def create_login_rate_limits_table(conn):
    """Create the shared login-attempt rate-limit table."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS login_rate_limits (
            scope TEXT NOT NULL,
            identifier TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 1,
            expires_at TIMESTAMPTZ NOT NULL,
            PRIMARY KEY (scope, identifier)
        );

        CREATE INDEX IF NOT EXISTS login_rate_limits_expires_at_idx
        ON login_rate_limits (expires_at);
        """
    )
    conn.commit()


def create_team_capacity_table(conn):
    """Create the team_capacity table if it does not exist."""
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS team_capacity (
            id SERIAL PRIMARY KEY,
            person_id INTEGER NOT NULL,
            period_start TIMESTAMP NOT NULL,
            period_end TIMESTAMP NOT NULL,
            scheduled_hours INTEGER NOT NULL,
            time_off_hours INTEGER NOT NULL,
            person_name TEXT NOT NULL,
            CONSTRAINT team_capacity_person_period_unique
                UNIQUE (person_id, period_start)
        );
        """
    )
    conn.commit()


if __name__ == "__main__":
    ensure_tables_exist()
    print("SmartJira database tables are ready.")
