import hashlib
import json
import os

from app.assessment_document_files import private_document_bytes, unread_document_ranges


def document_json(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode()


class AssessmentDocumentBundle:
    def __init__(self, root, prompt, *, inline=False, planning_pages=False):
        self.root, self.documents, self.inline = root, {}, inline
        self.optional = set()
        self.directory = root / "source-documents"
        self.directory.mkdir(mode=0o700)
        self.node = {"inline_sha256": hashlib.sha256(document_json(prompt)).hexdigest()} if inline else self.store(self.encode(prompt, ""), "")
        self.manifest = {"policy": 1, "root": self.node, "documents": list(self.documents.values())}
        if planning_pages:
            self.manifest["planning_pages"] = True
        self.manifest_path = root / "source-document-manifest.json"
        self.manifest_path.write_bytes(document_json(self.manifest))
        self.manifest_path.chmod(0o600)
        if not self.matches_prompt(prompt):
            raise ValueError("Dateiverweise erhalten nicht den vollständigen unveränderten Prüfauftrag")

    def matches_prompt(self, prompt):
        if self.inline:
            return self.node == {"inline_sha256": hashlib.sha256(document_json(prompt)).hexdigest()}
        return self.restore(self.node) == prompt

    def bind_optional(self, documents):
        required = set(self.documents)
        for key, text in documents.items():
            ref = self.store({"literal": text}, "/shared_file_reviews/" + key)
            if ref["document"] != key:
                raise ValueError("Originaldatei für eine optionale Gegenprüfung hat sich geändert")
            if key not in required:
                self.optional.add(key)
        self.manifest.update(documents=list(self.documents.values()), optional_documents=sorted(self.optional))
        self.manifest_path.write_bytes(document_json(self.manifest))

    def store(self, node, pointer):
        content = document_json(node)
        digest = hashlib.sha256(content).hexdigest()
        if digest not in self.documents:
            if len(self.documents) >= 4096 or sum(entry["bytes"] for entry in self.documents.values()) + len(content) > 128 * 1024 * 1024:
                raise ValueError("Prüfdokumente überschreiten den begrenzten eigenen Auftragsspeicher")
            path = self.directory / (digest + ".json")
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(content)
            self.documents[digest] = {
                "id": digest,
                "path": "source-documents/" + path.name,
                "sha256": digest,
                "bytes": len(content),
                "characters": len(content),
                "pointers": [],
            }
        if pointer not in self.documents[digest]["pointers"]:
            self.documents[digest]["pointers"].append(pointer)
        return {"document": digest}

    def encode(self, value, pointer):
        if len(document_json(value)) <= 32700:
            return {"literal": value}
        if isinstance(value, dict):
            children = {key: self.encode(child, pointer + "/" + key.replace("~", "~0").replace("/", "~1")) for key, child in value.items()}
            node = {"object": children}
        elif isinstance(value, list):
            node = {"array": [self.encode(child, pointer + "/" + str(index)) for index, child in enumerate(value)]}
        else:
            node = {"literal": value}
        return self.store(node, pointer)

    def restore(self, node):
        if set(node) == {"document"}:
            entry = self.documents[node["document"]]
            path = self.root / entry["path"]
            content = private_document_bytes(path, entry["bytes"])
            if len(content) != entry["bytes"] or hashlib.sha256(content).hexdigest() != entry["sha256"]:
                raise ValueError("Prüfdokument wurde seit seiner vollständigen Übergabe verändert")
            return self.restore(json.loads(content))
        if set(node) == {"literal"}:
            return node["literal"]
        if set(node) == {"array"}:
            return [self.restore(child) for child in node["array"]]
        if set(node) == {"object"}:
            return {key: self.restore(child) for key, child in node["object"].items()}
        raise ValueError("Prüfdokument enthält eine unbekannte vollständige Referenzart")

    def delivery_progress(self):
        lengths = {key: entry["characters"] for key, entry in self.documents.items()}
        missing, read_ranges = unread_document_ranges(self.root / "source-document-reads.jsonl", lengths)
        required = {key: length for key, length in lengths.items() if key not in self.optional}
        pending = {key: gaps for key, gaps in missing.items() if key in required}
        return {
            "documents": len(required),
            "completed_documents": len(required) - len(pending),
            "contiguous_characters": sum(pending[key][0][0] if key in pending else size for key, size in required.items()),
            "total_characters": sum(required.values()),
            "read_ranges": read_ranges,
        }

    def verify_delivery(self, prompt):
        if private_document_bytes(self.manifest_path, 1048576) != document_json(self.manifest) or not self.matches_prompt(prompt):
            raise ValueError("Dateibasierter Prüfauftrag wurde während der Prüfung verändert")
        for key in self.optional:
            self.restore({"document": key})
        progress = self.delivery_progress()
        if progress["completed_documents"] != progress["documents"]:
            raise ValueError(
                f"Prüfdokument wurde nicht vollständig ausgeliefert ({progress['completed_documents']}/{progress['documents']}). "
                "Im neuen Prüfauftrag read_source_documents mit requests=[] wiederholen, bis die Antwort [] ist."
            )
