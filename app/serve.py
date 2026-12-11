import os
import signal
import subprocess
import sys
import threading
from contextlib import suppress

from app.local_browser_runtime import local_browser_runtime


def serve():
    runtime = local_browser_runtime()
    stopped = threading.Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stopped.set())
    commands = [
        [sys.executable, "-m", "app.website_project_gateway"],
        [sys.executable, "-m", "gunicorn", "--config", "gunicorn_conf.py", "app:create_app()"],
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.live_server:create_live_app",
            "--factory",
            "--host",
            "0.0.0.0",
            "--port",
            "5001",
            "--no-access-log",
            "--timeout-graceful-shutdown",
            "10",
        ],
    ]
    if os.environ.get("WORKER_ENABLED") == "true":
        commands.append([sys.executable, "-m", "app.worker_process"])
    if os.environ.get("WEBSITE_LOCAL_PREVIEW") == "true":
        if os.environ.get("DASHBOARD_RELEASE", "local") != "local":
            raise ValueError("Lokale Vorschauen dürfen nur im lokalen Dashboard starten")
        commands.append([sys.executable, "-m", "app.local_preview_server"])
    if runtime:
        commands.append(["node", "/application/browser/main.js"])
    children = []
    result = 0
    try:
        for command in commands:
            identity = runtime["browser" if command[0] == "node" else "application"] if runtime else {}
            children.append(subprocess.Popen(command, start_new_session=True, **identity))
        while not stopped.wait(0.25):
            failed = next((child for child in children if child.poll() is not None), None)
            if failed:
                result = failed.returncode or 1
                break
    finally:
        for child in children:
            if child.poll() is None:
                with suppress(ProcessLookupError):
                    os.killpg(child.pid, signal.SIGTERM)
        for child in children:
            try:
                child.wait(timeout=15)
            except subprocess.TimeoutExpired:
                with suppress(ProcessLookupError):
                    os.killpg(child.pid, signal.SIGKILL)
                child.wait()
    return result


if __name__ == "__main__":
    raise SystemExit(serve())
