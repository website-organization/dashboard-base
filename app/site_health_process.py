import json
import os
import signal
import subprocess
import sys
from contextlib import suppress
from pathlib import Path

from app.probe_protocol import health_result
from app.site_health_http import inspect_site


def collect_site_health(url, authorization=None, timeout=40, anonymous_status=401):
    if not isinstance(url, str) or len(url) > 4096 or authorization is not None and (not isinstance(authorization, str) or len(authorization) > 4096):
        raise ValueError("Begrenzte Website-Prüfung erforderlich")
    if type(timeout) not in {int, float} or not 0 < timeout <= 60:
        raise ValueError("Begrenzte Website-Prüfzeit erforderlich")
    if type(anonymous_status) is not int or anonymous_status not in {200, 401, 403}:
        raise ValueError("Bekannter anonymer Zugriffsstatus erforderlich")
    environment = {"PATH": os.environ.get("PATH", os.defpath), "LANG": "C.UTF-8"}
    for name in ["SSL_CERT_FILE", "SSL_CERT_DIR", "WEBSITE_LOCAL_PREVIEW", "DASHBOARD_RELEASE"]:
        if os.environ.get(name):
            environment[name] = os.environ[name]
    process = subprocess.Popen(
        [sys.executable, "-m", "app.site_health_process"],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        body = {"url": url, "authorization": authorization, "anonymous_status": anonymous_status}
        output, _ = process.communicate(json.dumps(body).encode(), timeout=timeout)
    except BaseException as error:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)
        if isinstance(error, subprocess.TimeoutExpired):
            return {"status": "FAILED", "failures": ["TIMEOUT"], "responses": {}}
        raise
    if process.returncode or len(output) > 32768:
        return {"status": "FAILED", "failures": ["CHECK_UNAVAILABLE"], "responses": {}}
    try:
        result = json.loads(output)
    except (ValueError, UnicodeError):
        result = None
    if not health_result(result, url, authorization, anonymous_status):
        return {"status": "FAILED", "failures": ["CHECK_UNAVAILABLE"], "responses": {}}
    return result


if __name__ == "__main__":
    try:
        request = json.loads(sys.stdin.buffer.read(16384))
        sys.stdout.write(json.dumps(inspect_site(request["url"], request.get("authorization"), request.get("anonymous_status", 401))))
    except Exception:
        raise SystemExit(2) from None
