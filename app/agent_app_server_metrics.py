import json
import os
from contextlib import suppress
from pathlib import Path


def update_server_metrics(server):
    with suppress(OSError), server.lock:
        temporary = server.metrics_path.with_suffix(".pending")
        descriptor = os.open(temporary, os.O_CREAT | os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "w") as stream:
            json.dump({"pid": server.process.pid, "active_calls": len(server.events)}, stream)
        temporary.replace(server.metrics_path)


def metrics_path(directory, pid):
    return Path(directory) / f".mapping-app-server-{pid}.json"
