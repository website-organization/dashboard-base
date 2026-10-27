import base64
import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path


def fetch(url, authorization, optional=False):
    request = urllib.request.Request(url, headers={"Authorization": authorization, "User-Agent": "dashboard-server-bootstrap"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        if optional and error.code in {401, 403}:
            return None
        raise SystemExit(f"Required access unavailable: {url} (HTTP {error.code})") from None


def encrypt(payload, public_key, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            "openssl",
            "pkeyutl",
            "-encrypt",
            "-pubin",
            "-inkey",
            str(public_key),
            "-pkeyopt",
            "rsa_padding_mode:oaep",
            "-pkeyopt",
            "rsa_oaep_md:sha256",
            "-pkeyopt",
            "rsa_mgf1_md:sha256",
        ],
        input=json.dumps(payload).encode(),
        capture_output=True,
        check=True,
    )
    destination.write_bytes(result.stdout)
    destination.chmod(0o600)


def main():
    token = os.environ.get("DEVOPS_TOKEN", "")
    if not token:
        raise SystemExit("DEVOPS_TOKEN is required")
    login = fetch("https://api.github.com/user", f"Bearer {token}")["login"]
    for name in ["dashboard-devops", "bievjucs-websites-devops"]:
        fetch(f"https://api.github.com/repos/website-organization/{name}", f"Bearer {token}")
    basic = base64.b64encode(f"{login}:{token}".encode()).decode()
    images_available = True
    for name in ["dashboard-backend", "dashboard-admin", "dashboard-freelancer"]:
        url = f"https://ghcr.io/token?service=ghcr.io&scope=repository:website-organization/{name}:pull"
        authorization = fetch(url, f"Basic {basic}", optional=True)
        tags = None
        if authorization:
            tags = fetch(f"https://ghcr.io/v2/website-organization/{name}/tags/list", f"Bearer {authorization['token']}", optional=True)
        images_available = images_available and tags is not None
    encrypt({"username": login, "token": token}, Path(".github/server-bootstrap-public.pem"), Path(".local/server-token.enc"))
    print("Private repository reads verified; access encrypted exclusively for the dashboard server.")
    if images_available:
        print("Image reads verified.")
    else:
        print("::warning::Image reads unavailable; read:packages and package access are still required.")


if __name__ == "__main__":
    main()
