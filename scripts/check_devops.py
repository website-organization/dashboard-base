import re
import subprocess
import sys
from pathlib import Path

import yaml

repository = Path(sys.argv[1])
for path in repository.rglob("*"):
    if not path.is_file() or {".git", "__pycache__"}.intersection(path.parts):
        continue
    lines = path.read_text().splitlines()
    if len(lines) > 150 or any(len(line) > 150 for line in lines):
        raise SystemExit(f"Dateigrenze verletzt: {path}")
result = subprocess.check_output(["kubectl", "kustomize", str(repository)], text=True)
objects = list(yaml.safe_load_all(result))
assert not any(resource["kind"] == "Secret" for resource in objects)
deployments = [resource for resource in objects if resource["kind"] == "Deployment"]
assert {resource["metadata"]["name"] for resource in deployments} == {"flask", "admin", "freelancer", "mock-browser"}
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
browser = next(resource for resource in deployments if resource["metadata"]["name"] == "mock-browser")
specification = browser["spec"]["template"]["spec"]
assert specification["automountServiceAccountToken"] is False
assert specification["securityContext"] == {"runAsUser": 10002, "runAsGroup": 10001, "runAsNonRoot": True}
assert len(specification["containers"]) == 1 and not specification.get("initContainers")
container = specification["containers"][0]
assert not container.get("envFrom")
assert {value["name"] for value in container["env"]} == {"HOME", "MOCK_BROWSER_REQUESTS", "MOCK_BROWSER_RESPONSES"}
assert container["securityContext"] == {
    "allowPrivilegeEscalation": False,
    "readOnlyRootFilesystem": True,
    "capabilities": {"drop": ["ALL"]},
    "seccompProfile": {"type": "Localhost", "localhostProfile": "website-project/mock-browser.json"},
}
assert {entry["mountPath"] for entry in container["volumeMounts"]} == {
    "/run/mock-browser/requests",
    "/run/mock-browser/responses",
    "/tmp",
    "/dev/shm",
}
assert next(entry for entry in container["volumeMounts"] if entry["name"] == "mock-requests")["readOnly"] is True
policy = next(resource for resource in objects if resource["kind"] == "NetworkPolicy" and resource["metadata"]["name"] == "mock-browser")
assert policy["spec"]["ingress"] == [] and set(policy["spec"]["policyTypes"]) == {"Ingress", "Egress"}
assert policy["spec"]["egress"][1] == {
    "to": [
        {
            "namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "kube-system"}},
            "podSelector": {"matchLabels": {"app.kubernetes.io/name": "traefik"}},
        }
    ],
    "ports": [{"protocol": "TCP", "port": 8443}],
}
assert policy["spec"]["egress"][2] == {
    "to": [{"ipBlock": {"cidr": "31.70.152.194/32"}}, {"ipBlock": {"cidr": "213.165.93.96/32"}}],
    "ports": [{"protocol": "TCP", "port": 443}],
}
print("Drei Image-Versionen, drei App-Deployments und isolierter Mock-Browser ohne Secrets; genau eine App-Secret-Referenz geprüft.")
