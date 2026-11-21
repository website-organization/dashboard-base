import hashlib
import json
import os
import stat
from pathlib import Path
from tempfile import TemporaryDirectory

from app.agent_files import AgentFileError
from app.runner_commands import run_command


def prepared_formatter_identity(repository):
    names = ["package.json", "justfile", ".prettierrc.json", "scripts/format-prepared.ts", "node_modules/prettier/package.json"]
    contents = {}
    for name in names:
        path = repository.root / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
            raise AgentFileError("Vorbereitete Formatierung benötigt ihre begrenzten unveränderten Root-Werkzeuge")
        contents[name] = path.read_bytes()
    expected = json.loads(contents["package.json"])["devDependencies"]["prettier"]
    actual = json.loads(contents["node_modules/prettier/package.json"])["version"]
    if expected != actual:
        raise AgentFileError("Vorbereitete Formatierung benötigt die exakt festgelegte Root-Formatterversion")
    digest = hashlib.sha256(json.dumps({name: hashlib.sha256(content).hexdigest() for name, content in contents.items()}, sort_keys=True).encode())
    return {"policy": 1, "version": actual, "source_sha256": digest.hexdigest()}


def read_formatted_response(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as source:
        attributes = os.fstat(source.fileno())
        if not stat.S_ISREG(attributes.st_mode) or attributes.st_uid != os.geteuid() or stat.S_IMODE(attributes.st_mode) != 0o600:
            raise AgentFileError("Vorbereitete Formatierung benötigt ihre geschützte eigene Antwort")
        if not 0 < attributes.st_size <= 16 * 1024 * 1024:
            raise AgentFileError("Vorbereitete Formatierungsantwort überschreitet ihre Textgrenze")
        content = source.read(16 * 1024 * 1024 + 1)
        if len(content) != attributes.st_size:
            raise AgentFileError("Vorbereitete Formatierungsantwort wurde während des Lesens verändert")
    return json.loads(content)


def run_prepared_formatter(repository, workspace, files, identity):
    with TemporaryDirectory(prefix="prepared-format-", dir=workspace.root) as temporary:
        request = Path(temporary) / "request.json"
        request.write_text(json.dumps({"policy": 1, "slug": workspace.slug, "files": files}, ensure_ascii=False))
        request.chmod(0o600)
        run_command(["just", "format-prepared", str(request)], repository.root, repository.environment)
        result = read_formatted_response(Path(str(request) + ".result"))
    repository.check_scope()
    if prepared_formatter_identity(repository) != identity:
        raise AgentFileError("Root-Formatter wurde während der Originalmodulvorbereitung verändert")
    if not isinstance(result, dict) or set(result) != {"policy", "prettier_version", "files"} or result["policy"] != 1:
        raise AgentFileError("Vorbereitete Formatierung besitzt keinen vollständigen nativen Antwortvertrag")
    if result["prettier_version"] != identity["version"] or not isinstance(result["files"], dict) or set(result["files"]) != set(files):
        raise AgentFileError("Vorbereitete Formatierung enthält fremde oder fehlende Originalmodule")
    return result["files"]
