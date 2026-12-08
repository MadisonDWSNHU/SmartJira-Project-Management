"""Helpers for starting, checking, and stopping the gRPC daemon."""

import logging
import os
import signal
import socket
import subprocess
import sys
import time

from app.utils.env_config import DAEMON_API_KEY, DAEMON_PORT

HOST = "127.0.0.1"
PORT = DAEMON_PORT
PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
log = logging.getLogger(__name__)


def daemon_is_running():
    """Return True when the daemon is listening on the configured port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        return sock.connect_ex((HOST, PORT)) == 0


def start_daemon():
    """Start the gRPC daemon and wait until its port is accepting traffic."""
    log.info("Starting gRPC daemon...")
    env = os.environ.copy()
    env["DAEMON_API_KEY"] = DAEMON_API_KEY
    env["PYTHONPATH"] = (
        PROJECT_ROOT
        if not env.get("PYTHONPATH")
        else f"{PROJECT_ROOT}{os.pathsep}{env['PYTHONPATH']}"
    )
    launch_code = (
        "from app.scheduler_daemon.schedule_daemon import serve; serve()"
    )
    # pylint: disable=consider-using-with
    process = subprocess.Popen(
        [sys.executable, "-c", launch_code],
        cwd=PROJECT_ROOT,
        env=env,
    )
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if daemon_is_running():
            return
        if process.poll() is not None:
            raise RuntimeError(
                "The scheduler daemon exited before opening port "
                f"{PORT} (exit code {process.returncode})."
            )
        time.sleep(0.2)
    raise RuntimeError(
        f"The scheduler daemon did not open port {PORT} within 10 seconds."
    )


def ensure_daemon():
    """Start the daemon if it is not already running."""
    if not daemon_is_running():
        start_daemon()
    else:
        log.info("Daemon already running")


def kill_daemon():
    """Stop the daemon process if it is running."""
    if not daemon_is_running():
        log.info("Daemon is not running")
        return "Daemon is not running"

    log.info("Killing gRPC daemon...")

    if sys.platform.startswith("win"):
        _kill_daemon_windows()
    else:
        _kill_daemon_unix()
    return "Daemon killed."


def _kill_daemon_unix():
    """Stop the daemon on Unix-like systems."""
    try:
        pids = (
            subprocess.check_output(["lsof", "-ti", f"tcp:{PORT}"], text=True)
            .strip()
            .splitlines()
        )

        for pid in pids:
            os.kill(int(pid), signal.SIGTERM)

    except FileNotFoundError as exc:
        log.error("Cannot stop daemon: lsof is not installed: %s", exc)
    except subprocess.CalledProcessError:
        log.error("Failed to find daemon process")


def _kill_daemon_windows():
    """Stop the daemon on Windows by killing the listening process."""
    result = subprocess.check_output(["netstat", "-ano"], text=True)

    for line in result.splitlines():
        if f":{PORT}" in line and "LISTENING" in line:
            pid = line.split()[-1]
            subprocess.run(
                ["taskkill", "/PID", pid, "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
