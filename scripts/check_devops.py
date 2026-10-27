import re
import subprocess
import sys
from pathlib import Path

import yaml

repository = Path(sys.argv[1])
for path in repository.rglob("*"):
    if not path.is_file() or ".git" in path.parts:
        continue
    lines = path.read_text().splitlines()
    if len(lines) > 150 or any(len(line) > 150 for line in lines):
        raise SystemExit(f"Dateigrenze verletzt: {path}")
result = subprocess.check_output(["kubectl", "kustomize", str(repository)], text=True)
objects = list(yaml.safe_load_all(result))
assert not any(resource["kind"] == "Secret" for resource in objects)
deployments = [resource for resource in objects if resource["kind"] == "Deployment"]
assert len(deployments) == 3
images, secrets = set(), set()
for deployment in deployments:
    specification = deployment["spec"]["template"]["spec"]
    for container in specification["containers"] + specification.get("initContainers", []):
        images.add(container["image"])
        secrets.update(entry["secretRef"]["name"] for entry in container.get("envFrom", []) if "secretRef" in entry)
assert secrets == {"flask-master"}
assert len(images) == 3 and all(
    re.fullmatch(r"ghcr.io/website-organization/dashboard-(backend|admin|freelancer):sha-[0-9a-f]{40}", image) for image in images
)
assert len({image.rsplit(":", 1)[1] for image in images}) == 1
print("Kustomize rendert drei versionierte Deployments mit genau einer manuell verwalteten App-Secret-Referenz.")
