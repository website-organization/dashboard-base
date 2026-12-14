import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path
from runpy import run_path

document_files = run_path(str(Path(__file__).with_name("assessment_document_files.py")))
private_document_bytes = document_files["private_document_bytes"]
unread_document_ranges = document_files["unread_document_ranges"]
SourceImageReader = run_path(str(Path(__file__).with_name("source_image_server.py")))["SourceImageReader"]
maximum_read_characters = 131072
planning_read_characters = 24576


class SourceDocumentReader:
    def __init__(self, manifest_path):
        root = manifest_path.parent
        if root.is_symlink() or (root / "source-documents").is_symlink() or manifest_path.is_symlink():
            raise ValueError("Originaldokumente benötigen ihren eigenen geschützten Auftragsordner")
        for directory in [root, root / "source-documents"]:
            if not directory.is_dir() or directory.stat().st_uid != os.geteuid() or stat.S_IMODE(directory.stat().st_mode) != 0o700:
                raise ValueError("Originaldokumente benötigen ihren privaten eigenen Auftragsordner")
        manifest = json.loads(private_document_bytes(manifest_path, 1048576))
        if manifest.get("policy") != 1 or not isinstance(manifest.get("documents"), list) or len(manifest["documents"]) > 4096:
            raise ValueError("Originaldokumente benötigen ihr vollständiges eigenes Manifest")
        if not manifest["documents"]:
            node = manifest.get("root")
            if not isinstance(node, dict) or set(node) != {"inline_sha256"} or not re.fullmatch(r"[a-f0-9]{64}", str(node["inline_sha256"])):
                raise ValueError("Leere Dokumentliste benötigt den gebundenen direkt übergebenen Auftrag")
        self.documents, self.audit = {}, root / "source-document-reads.jsonl"
        self.optional = set(manifest.get("optional_documents", []))
        self.page_size = planning_read_characters if manifest.get("planning_pages") is True else maximum_read_characters
        for entry in manifest["documents"]:
            identifier = entry["id"]
            if not isinstance(identifier, str) or not re.fullmatch(r"[a-f0-9]{64}", identifier) or identifier in self.documents:
                raise ValueError("Originaldokument besitzt keine eindeutige eigene Kennung")
            if entry["path"] != "source-documents/" + identifier + ".json" or entry["sha256"] != identifier:
                raise ValueError("Originaldokument gehört nicht zu seinem eigenen Manifestpfad")
            if type(entry["bytes"]) is not int or not 0 < entry["bytes"] <= 128 * 1024 * 1024:
                raise ValueError("Originaldokument überschreitet seinen begrenzten Auftragsumfang")
            content = private_document_bytes(root / entry["path"], entry["bytes"])
            if len(content) != entry["bytes"] or hashlib.sha256(content).hexdigest() != identifier:
                raise ValueError("Originaldokument stimmt nicht mit seinen vollständig gebundenen Bytes überein")
            text = content.decode("ascii")
            if len(text) != entry["characters"] or sum(len(value) for value in self.documents.values()) + len(text) > 128 * 1024 * 1024:
                raise ValueError("Originaldokumente überschreiten ihren vollständig gebundenen Auftragsumfang")
            self.documents[identifier] = text

    def next_requests(self):
        missing, _ = unread_document_ranges(self.audit, {key: len(text) for key, text in self.documents.items()})
        requests, remaining = [], self.page_size
        for identifier, gaps in missing.items():
            if identifier in self.optional:
                continue
            for start, end in gaps:
                limit = min(remaining, end - start)
                requests.append({"id": identifier, "offset": start, "limit": limit})
                remaining -= limit
                if not remaining or len(requests) == 8:
                    return requests
        return requests

    def read(self, arguments):
        if not isinstance(arguments, dict) or set(arguments) != {"requests"}:
            raise ValueError("Originaldokumente benötigen eindeutige eigene Leseanfragen")
        requests = arguments["requests"]
        if requests == []:
            requests = self.next_requests()
            if not requests:
                return []
        if not isinstance(requests, list) or not 1 <= len(requests) <= 8:
            raise ValueError("Originaldokumente benötigen höchstens acht eigene Lesebereiche")
        result, audit, total = [], [], 0
        for request in requests:
            if not isinstance(request, dict) or not {"id"} <= set(request) <= {"id", "offset", "limit"}:
                raise ValueError("Originaldokument-Leseanfrage enthält fremde Felder")
            identifier, start, limit = request["id"], request.get("offset", 0), request.get("limit", self.page_size)
            if not isinstance(identifier, str) or identifier not in self.documents:
                raise ValueError("Originaldokument gehört nicht zum eigenen Auftragsmanifest")
            content = self.documents[identifier]
            if type(start) is not int or type(limit) is not int or not 0 <= start < len(content) or not 1 <= limit <= self.page_size:
                raise ValueError("Originaldokument-Lesebereich ist ungültig")
            end = min(start + limit, len(content))
            total += end - start
            if total > self.page_size:
                raise ValueError("Originaldokument-Leseantwort überschreitet ihren begrenzten Gesamtumfang")
            result.append({"id": identifier, "offset": start, "end": end, "characters": len(content), "content": content[start:end]})
            audit.append({"id": identifier, "start": start, "end": end})
        descriptor = os.open(self.audit, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "a") as stream:
            metadata = os.fstat(stream.fileno())
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid() or stat.S_IMODE(metadata.st_mode) != 0o600:
                raise ValueError("Originaldokument-Lesenachweis benötigt seine geschützte eigene Datei")
            if metadata.st_size > 4 * 1024 * 1024:
                raise ValueError("Originaldokument-Lesenachweis überschreitet seinen begrenzten Umfang")
            stream.write("".join(json.dumps(entry) + "\n" for entry in audit))
        return result


def serve_source_documents(manifest_path):
    reader, images = SourceDocumentReader(manifest_path), SourceImageReader(manifest_path)
    image_tools = {tool["name"] for tool in images.tools()}
    request_schema = {"type": "object", "properties": {"id": {"type": "string"}, "offset": {"type": "integer"}, "limit": {"type": "integer"}}}
    request_schema["properties"]["offset"]["minimum"] = 0
    request_schema["properties"]["limit"].update(minimum=1, maximum=reader.page_size, default=reader.page_size)
    request_schema.update(required=["id"], additionalProperties=False)
    schema = {"type": "object", "properties": {"requests": {"type": "array", "minItems": 0, "maxItems": 8, "items": request_schema}}}
    schema.update(required=["requests"], additionalProperties=False)
    for line in sys.stdin:
        if len(line) > 1048576:
            raise ValueError("Originaldokument-Protokoll überschreitet seine Eingabegrenze")
        request = json.loads(line)
        if "id" not in request:
            continue
        try:
            method = request.get("method")
            if method == "initialize":
                result = {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "original-documents", "version": "1"},
                }
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                tool = {
                    "name": "read_source_documents",
                    "description": "Empty requests fetch unread required ranges. An empty result means required delivery is complete.",
                    "inputSchema": schema,
                }
                tool["annotations"] = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
                result = {"tools": [tool, *images.tools()]}
            elif method == "tools/call" and request.get("params", {}).get("name") == "read_source_documents":
                content = json.dumps(reader.read(request["params"].get("arguments")), ensure_ascii=True)
                result = {"content": [{"type": "text", "text": content}]}
            elif method == "tools/call" and request.get("params", {}).get("name") in image_tools:
                result = {"content": images.call(request["params"]["name"], request["params"].get("arguments"))}
            else:
                raise ValueError("Unbekannte Originaldokument-Anfrage")
            response = {"jsonrpc": "2.0", "id": request["id"], "result": result}
        except (ValueError, TypeError, KeyError, OSError):
            response = {"jsonrpc": "2.0", "id": request["id"], "error": {"code": -32602, "message": "Invalid own source-document request"}}
        print(json.dumps(response), flush=True)


if __name__ == "__main__":
    serve_source_documents(Path(sys.argv[1]))
