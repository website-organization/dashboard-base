import os
import signal
import subprocess
import sys
import threading


def serve():
    stopped = threading.Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stopped.set())
    commands = [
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
    children = []
    result = 0
    try:
        for command in commands:
            children.append(subprocess.Popen(command, start_new_session=True))
        while not stopped.wait(0.25):
            failed = next((child for child in children if child.poll() is not None), None)
            if failed:
                result = failed.returncode or 1
                break
    finally:
        for child in children:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGTERM)
        for child in children:
            try:
                child.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
    return result


if __name__ == "__main__":
    raise SystemExit(serve())
