"""gRPC daemon for scheduling and clearing sync jobs."""

# pylint: disable=no-member

import threading
from concurrent import futures
from datetime import datetime
from datetime import time as dtime
from datetime import timedelta, timezone

import grpc
import requests

from app.scheduler_daemon import scheduler_pb2, scheduler_pb2_grpc
from app.utils.env_config import DAEMON_API_KEY, DAEMON_PORT, PORT_TO_RUN


def next_daily_run(hour: int, minute: int) -> datetime:
    """Return the next UTC datetime for the requested hour and minute."""
    now = datetime.now(timezone.utc)
    target_time = dtime(hour=hour, minute=minute)

    run_at = datetime.combine(now.date(), target_time, tzinfo=timezone.utc)

    if run_at <= now:
        run_at += timedelta(days=1)

    return run_at


class JobTriggerServicer(scheduler_pb2_grpc.JobTriggerServicer):
    """Implements the JobTrigger gRPC service."""

    def __init__(self):
        self.jobs: dict[str, threading.Timer] = {}
        self.lock = threading.Lock()

    def ScheduleJob(self, request, context):
        """Schedule a job and reschedule it after each run."""
        try:
            print("gRPC Daemon: Received ScheduleJob request:", request)
            job_id = request.job_name
            run_at = next_daily_run(request.hour, request.minute)
            now = datetime.now(timezone.utc)
            delay = (run_at - now).total_seconds()

            with self.lock:
                if job_id in self.jobs:
                    self.jobs[job_id].cancel()
                    print(f"gRPC Daemon: Rescheduling existing job: {job_id}")

                timer = threading.Timer(
                    delay,
                    self.run_and_reschedule,
                    args=(
                        job_id,
                        request.project_id,
                        request.hour,
                        request.minute,
                    ),
                )
                timer.daemon = True
                self.jobs[job_id] = timer
                timer.start()

            return scheduler_pb2.ScheduleResponse(
                accepted=True,
                message="Daily job scheduled",
            )
        except Exception as exc:
            print("gRPC Daemon ERROR:", repr(exc))
            raise

    def run_and_reschedule(self, job_id: str, project_id: str,
                           hour: int, minute: int):
        """Execute the job and schedule the next daily run."""
        self.run_job(job_id, project_id)

        next_run = next_daily_run(hour, minute)
        delay = (next_run - datetime.now(timezone.utc)).total_seconds()

        with self.lock:
            # Avoid rescheduling if jobs were cleared while this callback was running.
            if job_id not in self.jobs:
                return

            timer = threading.Timer(
                delay,
                self.run_and_reschedule,
                args=(job_id, project_id, hour, minute),
            )
            timer.daemon = True
            self.jobs[job_id] = timer
            timer.start()

    def ClearJobs(self, request, context):
        """Clear all scheduled jobs."""
        with self.lock:
            for job_id, timer in self.jobs.items():
                timer.cancel()
                print(f"gRPC Daemon: Cleared job: {job_id}")
            self.jobs.clear()
        print("gRPC Daemon: All jobs cleared.")
        return scheduler_pb2.ClearRequestResponse(
            accepted=True,
            message="All jobs cleared.",
        )

    def run_job(self, job_name, project_id):
        """Invoke the HTTP sync endpoint for a scheduled job."""
        print(f"gRPC Daemon: Running job via HTTP: {job_name}")

        try:
            response = requests.post(
                f"http://127.0.0.1:{PORT_TO_RUN}/sync/daemon",
                params={"project_id": project_id},
                headers={"x-api-key": DAEMON_API_KEY},
                timeout=30,
            )

            response.raise_for_status()
            print("gRPC Daemon: HTTP job succeeded:", response.status_code)

        except requests.RequestException as exc:
            print("gRPC Daemon: HTTP job failed:", exc)


def serve():
    """Start the gRPC server and block until it exits."""
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=50))
    scheduler_pb2_grpc.add_JobTriggerServicer_to_server(
        JobTriggerServicer(),
        server,
    )
    server.add_insecure_port(f"127.0.0.1:{DAEMON_PORT}")
    server.start()
    print(f"gRPC Daemon: listening on 127.0.0.1:{DAEMON_PORT}")
    server.wait_for_termination()


if __name__ == "__main__":
    serve()
