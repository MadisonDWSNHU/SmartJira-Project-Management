"""Helpers for syncing database-backed schedules into the daemon."""

# pylint: disable=import-error,consider-using-from-import

from contextlib import closing
from datetime import datetime, time, timezone

import grpc

import app.scheduler_daemon.scheduler_pb2 as scheduler_pb2
import app.scheduler_daemon.scheduler_pb2_grpc as scheduler_pb2_grpc
from app.database.setup import get_connection
from app.scheduler_daemon.manage_daemon import ensure_daemon
from app.utils.env_config import DAEMON_PORT


def normalize_datetime(value):
    """Convert a string time value to a ``datetime.time`` object."""
    if isinstance(value, time):
        return value

    if isinstance(value, str):
        # Adjust format if needed
        return time.fromisoformat(value)

    raise TypeError(f"Expected time or str, got {type(value)}")


def convert_local_time_to_utc(value: time) -> time:
    """Convert a local time value to UTC."""
    local_zone = datetime.now().astimezone().tzinfo
    local_dt = datetime.combine(datetime.now().date(), value).replace(
        tzinfo=local_zone,
    )
    return local_dt.astimezone(timezone.utc).time()


def clear_jobs_in_daemon():
    """
    Clears all scheduled jobs in the daemon.
    """
    ensure_daemon()

    with grpc.insecure_channel(f"127.0.0.1:{DAEMON_PORT}") as channel:
        stub = scheduler_pb2_grpc.JobTriggerStub(channel)
        stub.ClearJobs(scheduler_pb2.ClearRequest())


def send_sync_times_to_daemon():
    """
    Reads sync times from DB and schedules each one with the daemon.
    """
    ensure_daemon()
    clear_jobs_in_daemon()
    with closing(get_connection()) as db:
        db_items = get_all_sync_times_and_projects(db)
    responses = {}
    with grpc.insecure_channel(f"127.0.0.1:{DAEMON_PORT}") as channel:
        stub = scheduler_pb2_grpc.JobTriggerStub(channel)

        for item in db_items:
            project_id = item["project_id"]
            run_at = normalize_datetime(item["run_at"])
            run_at = convert_local_time_to_utc(run_at)
            job_name = f"sync_project:{project_id}:{item['time_slot']}"
            resp = stub.ScheduleJob(
                scheduler_pb2.ScheduleRequest(
                    job_name=job_name,
                    project_id=str(project_id),
                    hour=int(run_at.hour),
                    minute=int(run_at.minute),
                )
            )

            responses[job_name] = {
                "accepted": resp.accepted,
                "message": resp.message,
                "project_id": project_id,
                "time_slot": item["time_slot"],
                "run_at": run_at.isoformat(),
            }

    return responses


def get_all_sync_times_and_projects(database_connection):
    """
    Retrieve all sync times for configured projects from the database.

    Args:
        database_connection: The database connection object.
    """
    cursor = database_connection.cursor()
    cursor.execute(
        """
        SELECT sync_time.*
        FROM sync_time
        INNER JOIN project_link
            ON sync_time.sync_project_id =
               project_link.project_id;
        """
    )
    results = cursor.fetchall()

    sync_times = []
    for row in results:
        project_id = row["sync_project_id"]
        if row["sync_time_one"]:
            sync_times.append(
                {
                    "project_id": project_id,
                    "run_at": row["sync_time_one"],
                    "time_slot": "one",
                }
            )
        if row["sync_time_two"]:
            sync_times.append(
                {
                    "project_id": project_id,
                    "run_at": row["sync_time_two"],
                    "time_slot": "two",
                }
            )

    return sync_times
