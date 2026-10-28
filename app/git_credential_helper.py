import json
import os
import re
import stat
import sys
from pathlib import Path


def credential_response(filename, operation, request, repository="website-organization/bievjucs-websites.git"):
    if operation != "get":
        return ""
    values = {}
    for line in request.splitlines():
        if not line:
            break
        key, separator, value = line.partition("=")
        if separator and key in {"capability[]", "wwwauth[]"}:
            continue
        if not separator or key in values:
            return ""
        values[key] = value
    if repository not in {"website-organization/bievjucs-websites.git", "website-organization/bievjucs-websites-devops.git"}:
        raise ValueError("Git-Repository ist nicht zugelassen")
    expected = {"protocol": "https", "host": "github.com", "path": repository}
    if any(values.get(key) != value for key, value in expected.items()):
        return ""
    path = Path(filename)
    metadata = path.lstat()
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o077 or metadata.st_size > 4096:
        raise ValueError("Geschützte Git-Zugangsdatei erforderlich")
    credentials = json.loads(path.read_text())
    if set(credentials) != {"username", "token"}:
        raise ValueError("Ungültige Git-Zugangsdatei")
    username, token = credentials["username"], credentials["token"]
    if not isinstance(username, str) or not re.fullmatch(r"[A-Za-z0-9-]{1,100}", username):
        raise ValueError("Ungültiger Git-Benutzer")
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_]{20,300}", token):
        raise ValueError("Ungültiger Git-Zugang")
    if values.get("username", username) != username:
        return ""
    return f"username={username}\npassword={token}\n\n"


if __name__ == "__main__":
    try:
        if len(sys.argv) not in {3, 4}:
            raise ValueError("Git-Zugangsdatei und Operation erforderlich")
        request = sys.stdin.read(8193)
        if len(request) > 8192:
            raise ValueError("Git-Zugangsanfrage ist zu groß")
        repository = sys.argv[2] if len(sys.argv) == 4 else "website-organization/bievjucs-websites.git"
        sys.stdout.write(credential_response(sys.argv[1], sys.argv[-1], request, repository))
    except (OSError, ValueError, TypeError):
        raise SystemExit("Git-Zugang ist nicht verfügbar") from None
