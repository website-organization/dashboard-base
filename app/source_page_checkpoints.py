import hashlib
import json
import re

from app.build_artifact_files import json_artifact, read_artifact_file, write_artifact_file


class SourcePageCheckpoints:
    def __init__(self, build_id, number, scope="legacy"):
        from app.source_page_goal import page_capture_directory

        self.directory = page_capture_directory(build_id, number, "zustaende")
        self.scope = hashlib.sha256(scope.encode()).hexdigest()

    def publish(self, kind, key, record):
        metadata = self.metadata({key: record})[key]
        identity = hashlib.sha256(key.encode()).hexdigest()
        path = self.directory / f"{self.scope}-{kind}-{identity}.json"
        content = json_artifact({"scope": self.scope, "key": key, "record": metadata})
        if not path.exists() or read_artifact_file(path) != content:
            write_artifact_file(path, content)

    def recover(self, kind, records):
        for path in self.directory.glob(f"{self.scope}-{kind}-*.json"):
            value = json.loads(read_artifact_file(path))
            key = value.get("key")
            if not isinstance(key, str) or value.get("scope") != self.scope:
                raise ValueError("Unterseitenindex gehört nicht zum aktuellen Erfassungsdurchlauf")
            identity = hashlib.sha256(key.encode()).hexdigest()
            if path.name != f"{self.scope}-{kind}-{identity}.json" or not isinstance(value.get("record"), dict):
                raise ValueError("Unterseitenindex besitzt keine gültige eigene Zuordnung")
            records[key] = value["record"]
        self.restore(records)

    def restore(self, records):
        for record in records.values():
            reference = record.get("state_file")
            if reference:
                digest = reference.get("sha256")
                if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest) or reference.get("file") != digest + ".json":
                    raise ValueError("Unterseitenzustand besitzt keinen gültigen eigenen Dateiverweis")
                content = read_artifact_file(self.directory / reference["file"], maximum=reference["bytes"])
                if len(content) != reference["bytes"] or hashlib.sha256(content).hexdigest() != digest:
                    raise ValueError("Unterseitenzustand widerspricht seinem gesicherten Inhalt")
                record["state"] = json.loads(content)
            else:
                record.setdefault("state", {})

    def persist(self, record):
        content = json_artifact(record.get("state", {}))
        digest = hashlib.sha256(content).hexdigest()
        path = self.directory / (digest + ".json")
        if not path.exists():
            write_artifact_file(path, content)
        record["state_file"] = {"file": path.name, "sha256": digest, "bytes": len(content)}

    def metadata(self, records):
        result = {}
        for key, record in records.items():
            if "state_file" not in record:
                self.persist(record)
            result[key] = {name: value for name, value in record.items() if name != "state"}
        return result
