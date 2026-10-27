import subprocess
import sys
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
