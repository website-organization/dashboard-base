import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request


def request(url, headers):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as error:
        return error.code, {}, b""


def inspect_package(name, token, actor):
    repository = f"website-organization/{name}"
    metadata_headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    metadata_status, _, _ = request(f"https://api.github.com/orgs/website-organization/packages/container/{name}", metadata_headers)
    credentials = base64.b64encode(f"{actor}:{token}".encode()).decode()
    query = urllib.parse.urlencode({"service": "ghcr.io", "scope": f"repository:{repository}:pull,push"})
    status, _, content = request(f"https://ghcr.io/token?{query}", {"Authorization": f"Basic {credentials}"})
    proof = {"package": name, "metadata_status": metadata_status, "registry_token_status": status}
    if status != 200:
        return proof
    authorization = json.loads(content)["token"]
    if authorization.count(".") == 2:
        encoded_claims = authorization.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(encoded_claims + "=" * (-len(encoded_claims) % 4)))
        proof["reported_access"] = claims.get("access", [])
        proof["validity_seconds"] = claims.get("exp", 0) - claims.get("iat", 0)
    else:
        proof["token_format"] = "opaque"
    proof["manifests"] = []
    for commit in ["b3209b8e3a5a17b5679af6b727ce6c9d8061f9b1", "8f8356deb113bb5bba0c372bd6f66e0eed832e49"]:
        headers = {"Authorization": f"Bearer {authorization}", "Accept": "application/vnd.oci.image.index.v1+json"}
        status, response_headers, _ = request(f"https://ghcr.io/v2/{repository}/manifests/sha-{commit}", headers)
        digest = next((value for key, value in response_headers.items() if key.lower() == "docker-content-digest"), None)
        proof["manifests"].append({"commit": commit, "status": status, "digest": digest})
    return proof


def main():
    token = os.environ["REGISTRY_TOKEN"]
    actor = os.environ["GITHUB_ACTOR"]
    proofs = [inspect_package(f"dashboard-{name}", token, actor) for name in ["backend", "admin", "freelancer"]]
    print(json.dumps({"packages": proofs}, indent=2))


if __name__ == "__main__":
    main()
