import re
import subprocess
import sys

tag = sys.argv[1]
if not re.fullmatch(r"sha-[0-9a-f]{40}", tag):
    raise SystemExit("Vollständige Commit-basierte Image-Version erforderlich")
for frontend in ["backend", "admin", "freelancer"]:
    dockerfile = "Dockerfile" if frontend == "backend" else "Dockerfile.frontend"
    arguments = ["docker", "buildx", "build", "--push", "--file", dockerfile, "--tag", f"ghcr.io/website-organization/dashboard-{frontend}:{tag}"]
    arguments.extend(["--build-arg", f"DASHBOARD_RELEASE={tag.removeprefix('sha-')}"])
    if frontend != "backend":
        arguments.extend(["--build-arg", f"FRONTEND={frontend}"])
    subprocess.run([*arguments, "."], check=True)
