import json
from types import SimpleNamespace

from sqlalchemy import text

from app.build_artifact_files import ArtifactOwnerMismatch, artifact_manifest, json_artifact, load_artifact_blob, store_artifact_blob
from app.database import database

record_keys = {
    "resources": ("source_sha256", "resource_key"),
    "views": ("source_sha256", "page_index", "width"),
    "catalogues": ("catalogue_sha256",),
    "plans": ("input_sha256",),
    "presentations": ("capture_sha256",),
}
binary_fields = {"resources": {"content"}, "views": {"screenshot"}, "catalogues": set(), "plans": set(), "presentations": {"screenshot"}}
document_fields = {"resources": set(), "views": {"proof"}, "catalogues": {"catalogue"}, "plans": {"record"}, "presentations": {"proof"}}


class ArtifactRecord(SimpleNamespace):
    def __getattr__(self, name):
        reference = self._files.get(name)
        if reference is None:
            raise AttributeError(name)
        content = load_artifact_blob(self._directory, reference)
        value = json.loads(content) if name in document_fields[self._kind] else content
        self.__dict__[name] = value
        return value


def artifact_records(kind, build_id=None, *, snapshot=False, **matches):
    if kind not in record_keys:
        raise ValueError("Unbekannte Auftragsdateien")
    if build_id is None:
        identifiers = database.session.execute(text("SELECT id FROM website_builds ORDER BY id")).scalars().all()
        return [row for identifier in sorted(identifiers) for row in artifact_records(kind, identifier, snapshot=snapshot, **matches)]
    try:
        with artifact_manifest(build_id, create=False, snapshot=snapshot) as (directory, manifest):
            records = manifest["records"].get(kind, {})
            entries = list(records.values())
            for name, value in matches.items():
                entries = [
                    entry
                    for entry in entries
                    if (entry.get(name) in value if isinstance(value, (set, list, tuple, dict)) else entry.get(name) == value)
                ]
            rows = [ArtifactRecord(**entry, _directory=directory, _kind=kind) for entry in entries]
    except (FileNotFoundError, ArtifactOwnerMismatch):
        return []
    if kind == "views":
        return sorted(rows, key=lambda row: (row.page_index, -row.width))
    return sorted(rows, key=lambda row: row.resource_key if kind == "resources" else row.id)


def save_artifact_record(kind, build_id, **values):
    return save_artifact_records(kind, build_id, [values])[0]


def save_artifact_records(kind, build_id, batches):
    if kind not in record_keys:
        raise ValueError("Unbekannte Auftragsdateien")
    result = []
    with artifact_manifest(build_id, write=True) as (directory, manifest):
        records = manifest["records"].setdefault(kind, {})
        next_identifier = max((row["id"] for row in records.values()), default=0)
        for values in batches:
            key = json_artifact([values[name] for name in record_keys[kind]]).decode()
            if "id" in values:
                for previous_key, record in list(records.items()):
                    if previous_key != key and record["id"] == values["id"]:
                        records.pop(previous_key)
            previous = records.get(key, {})
            if not previous:
                next_identifier += 1
            identifier = previous.get("id", next_identifier)
            entry = {**previous, "build_id": build_id, "id": identifier, "_files": dict(previous.get("_files", {}))}
            for name, value in values.items():
                if name in binary_fields[kind] | document_fields[kind]:
                    content = json_artifact(value) if name in document_fields[kind] else value
                    entry["_files"][name] = store_artifact_blob(
                        directory, content, 5 if kind == "presentations" else 2 if kind == "plans" else 1, manifest.get("round", 1)
                    )
                else:
                    entry[name] = value
            records[key] = entry
            next_identifier = max(next_identifier, entry["id"])
            result.append(ArtifactRecord(**entry, _directory=directory, _kind=kind))
    return result


def delete_artifact_records(kind, build_id=None, **matches):
    selected = artifact_records(kind, build_id, **matches)
    if build_id is None:
        return sum(delete_artifact_records(kind, identifier, **matches) for identifier in {row.build_id for row in selected})
    with artifact_manifest(build_id, write=True) as (_, manifest):
        identifiers = {row.id for row in selected}
        records = manifest["records"].get(kind, {})
        manifest["records"][kind] = {key: row for key, row in records.items() if row["id"] not in identifiers}
    return len(selected)


def required_artifact(kind, build_id=None, **matches):
    rows = artifact_records(kind, build_id, **matches)
    if len(rows) != 1:
        raise ValueError("Auftragsdatei fehlt oder besitzt mehrere widersprüchliche Zuordnungen")
    return rows[0]


def persist_artifact_record(row):
    values = {key: value for key, value in vars(row).items() if not key.startswith("_") and key != "build_id"}
    for name in binary_fields[row._kind] | document_fields[row._kind]:
        values[name] = getattr(row, name)
    return save_artifact_record(row._kind, row.build_id, **values)


def artifact_storage_size(kind, build_id, field):
    return sum({row._files[field]["sha256"]: row._files[field]["bytes"] for row in artifact_records(kind, build_id)}.values())
