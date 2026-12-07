import fcntl
import json
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.agent_files import website_path
from app.build_artifact_files import read_artifact_file, write_artifact_file


class WebsiteFileClaims:
    def __init__(self, directory, *, media=False):
        self.directory = Path(directory)
        self.path = self.directory / "file-claims.json"
        self.media = media

    @contextmanager
    def locked(self):
        lock = self.directory / "file-claims.lock"
        lock.touch(mode=0o600, exist_ok=True)
        with lock.open("r+") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            claims = json.loads(read_artifact_file(self.path)) if self.path.exists() else {}
            now = datetime.now(UTC)
            claims = {name: value for name, value in claims.items() if datetime.fromisoformat(value["expires_at"]) > now}
            yield claims
            write_artifact_file(self.path, json.dumps(claims, ensure_ascii=True).encode())

    def claim(self, owner, names):
        if not names or len(names) != len(set(names)):
            raise ValueError("Dateireservierung benötigt eindeutige Dateipfade")
        for name in names:
            website_path(name, media=self.media)
        with self.locked() as claims:
            busy = {name: claims[name]["owner"] for name in names if name in claims and claims[name]["owner"] != owner}
            if busy:
                return {"claimed": [], "busy": busy}
            expiry = (datetime.now(UTC) + timedelta(minutes=2)).isoformat()
            for name in names:
                claims[name] = {"owner": owner, "expires_at": expiry}
            return {"claimed": names, "busy": {}}

    def renew(self, owner):
        with self.locked() as claims:
            expiry = (datetime.now(UTC) + timedelta(minutes=2)).isoformat()
            for value in claims.values():
                if value["owner"] == owner:
                    value["expires_at"] = expiry

    def require(self, owner, names):
        with self.locked() as claims:
            missing = [name for name in names if claims.get(name, {}).get("owner") != owner]
            if missing:
                raise ValueError("Dateien zuerst mit claim_files reservieren: " + ", ".join(sorted(missing)))

    def release(self, owner, names=None):
        with self.locked() as claims:
            for name in list(claims):
                if claims[name]["owner"] == owner and (names is None or name in names):
                    claims.pop(name)
        return {"released": names if names is not None else "all"}
