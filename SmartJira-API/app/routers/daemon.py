"""Router endpoints for daemon lifecycle and schedule management."""

import logging

from fastapi import Depends, HTTPException

from app.database.daemon import clear_jobs_in_daemon, send_sync_times_to_daemon
from app.scheduler_daemon.manage_daemon import kill_daemon
from app.schemas.daemon import DaemonConfigureResponse
from app.utils.auth import require_admin
from app.utils.router_errors import HandledAPIRouter

log = logging.getLogger(__name__)
router = HandledAPIRouter(
    prefix="/daemon", tags=["Daemon"], dependencies=[Depends(require_admin)]
)


@router.post("/send-schedule/", response_model=DaemonConfigureResponse)
def send_sync_schedules_to_daemon():
    """
    Send project sync times from the database to the daemon and ensure it is
    running.
    """
    try:
        responses = send_sync_times_to_daemon()
        return {
            "detail": "Project sync schedules sent to daemon.",
            "responses": responses,
        }
    except Exception as err:
        log.error(
            "Failed to send project sync schedules to daemon: %s",
            err,
            exc_info=True,
        )
        raise HTTPException(
            status_code=500,
            detail="Failed to send project sync schedules to daemon.",
        ) from err


@router.post("/kill", response_model=DaemonConfigureResponse)
def kill_daemon_endpoint(
    _: dict = Depends(require_admin),
):
    """
    Kill the gRPC daemon process.
    """
    try:
        detail = kill_daemon()
        return {"detail": detail}
    except Exception as err:
        log.error("Failed to kill daemon: %s", err, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to kill daemon.",
        ) from err


@router.delete("/clear-schedule/", response_model=DaemonConfigureResponse)
def clear_sync_schedules_in_daemon(
    _: dict = Depends(require_admin),
):
    """
    Clear the daemon's project sync schedules.
    Also ensure the daemon is running.
    """

    try:
        clear_jobs_in_daemon()
        return {
            "detail": "Project sync schedules cleared in daemon.",
        }
    except Exception as err:
        log.error(
            "Failed to clear project sync schedules in daemon: %s",
            err,
            exc_info=True,
        )
        raise HTTPException(
            status_code=500,
            detail="Failed to clear project sync schedules in daemon.",
        ) from err
