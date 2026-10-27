import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

repository = Path(sys.argv[1])
for path in repository.rglob("*.yaml"):
    lines = path.read_text().splitlines()
    if len(lines) > 150 or any(len(line) > 150 for line in lines):
        raise SystemExit(f"Dateigrenze verletzt: {path}")
configuration = yaml.safe_load((repository / "nginx.yaml").read_text())["data"]["nginx.conf"]
context = Path(".local/nginx-check")
context.mkdir(parents=True, exist_ok=True)
(context / "nginx.conf").write_text(configuration)
(context / "production.map").write_text("demo.example.com demo-a;\n")
(context / "Dockerfile").write_text(
    "FROM nginxinc/nginx-unprivileged:1.29.3-alpine\n"
    "COPY nginx.conf /etc/nginx/project/nginx.conf\n"
    "COPY production.map /etc/nginx/routes/production.map\n"
    "RUN nginx -t -c /etc/nginx/project/nginx.conf\n"
)
subprocess.run(["kubectl", "kustomize", str(repository)], check=True, stdout=subprocess.DEVNULL)
subprocess.run(
    ["docker", "build", "--add-host", "flask.website-dashboard.svc.cluster.local:127.0.0.1", "-t", "website-nginx-check:local", str(context)],
    check=True,
)
container = subprocess.check_output(
    [
        "docker",
        "run",
        "--detach",
        "--rm",
        "--read-only",
        "--user",
        "101:101",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--tmpfs",
        "/tmp:rw,nosuid,size=16m",
        "--add-host",
        "flask.website-dashboard.svc.cluster.local:127.0.0.1",
        "--publish",
        "127.0.0.1::8080",
        "--entrypoint",
        "nginx",
        "website-nginx-check:local",
        "-c",
        "/etc/nginx/project/nginx.conf",
        "-g",
        "daemon off;",
    ],
    text=True,
).strip()
try:
    address = subprocess.check_output(["docker", "port", container, "8080/tcp"], text=True).strip()
    for attempt in range(20):
        try:
            with urllib.request.urlopen(f"http://{address}/__health", timeout=2) as response:
                assert response.status == 204
            break
        except (urllib.error.URLError, ConnectionError):
            if attempt == 19:
                raise SystemExit("Nginx startet mit schreibgeschütztem Root-Dateisystem nicht") from None
            time.sleep(0.5)
    print("Nginx läuft ohne Root-Rechte mit schreibgeschütztem Root-Dateisystem; Healthcheck 204.")
finally:
    subprocess.run(["docker", "rm", "--force", container], check=False, capture_output=True)
