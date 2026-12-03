import json
import sys
from pathlib import Path

from app.build_artifact_files import read_artifact_file
from app.technical_cleanup_access import TechnicalWebsiteAccess


def tools():
    string = {"type": "string"}
    read = {"type": "object", "properties": {"path": string, "offset": {"type": "integer"}, "limit": {"type": "integer"}}, "required": ["path"]}
    entry = {"type": "object", "properties": {"path": string, "content": string}, "required": ["path", "content"], "additionalProperties": False}
    write = {"type": "object", "properties": {"files": {"type": "array", "items": entry}, "delete": {"type": "array", "items": string}}}
    write.update(required=["files", "delete"], additionalProperties=False)
    return [
        {"name": "list_website_files", "description": "List files in this website and whether each is writable.", "inputSchema": {"type": "object"}},
        {"name": "read_website_file", "description": "Read a file of this website; offset and limit select character ranges.", "inputSchema": read},
        {
            "name": "write_website_files",
            "description": "Apply code changes directly to this website. Rules and original media are protected.",
            "inputSchema": write,
        },
    ]


def serve(manifest_path):
    access = TechnicalWebsiteAccess(json.loads(read_artifact_file(Path(manifest_path), 1048576)))
    for line in sys.stdin:
        if len(line) > 2 * 1024 * 1024:
            raise ValueError("Website-Werkzeuganfrage ist zu groß")
        request = json.loads(line)
        if "id" not in request:
            continue
        try:
            method = request.get("method")
            if method == "initialize":
                result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "website-code", "version": "1"}}
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": tools()}
            elif method == "tools/call":
                parameters = request["params"]
                arguments = parameters.get("arguments") or {}
                name = parameters["name"]
                if name == "list_website_files":
                    value = access.files()
                elif name == "read_website_file":
                    value = access.read(arguments["path"], arguments.get("offset", 0), arguments.get("limit", 32768))
                elif name == "write_website_files":
                    value = access.write(arguments["files"], arguments["delete"])
                else:
                    raise ValueError("Unbekanntes Website-Werkzeug")
                result = {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False)}]}
            else:
                raise ValueError("Unbekannte Website-Anfrage")
            response = {"jsonrpc": "2.0", "id": request["id"], "result": result}
        except (ValueError, KeyError, TypeError, OSError, UnicodeError) as error:
            response = {"jsonrpc": "2.0", "id": request["id"], "result": {"isError": True, "content": [{"type": "text", "text": str(error)}]}}
        print(json.dumps(response), flush=True)
