import json
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

from app.agent_files import AgentFileError, check_website_text_style
from app.prepared_text_cache import verify_prepared_text_files
from app.prepared_text_formatter import read_formatted_response
from app.runner_commands import run_command
from app.website_source_formatting import managed_source_paths

tool_names = {"lint": "Lint", "typescript": "TypeScript", "formatting": "Formatierung", "bounds": "Dateigrenzen"}


def technical_tool(repository, workspace, progress, name):
    if getattr(repository, "independent", False):
        return repository.command(name)
    if name == "bounds":
        failures = []
        for entry in workspace.snapshot():
            if "content" not in entry:
                continue
            try:
                check_website_text_style(entry["content"], entry["path"])
            except AgentFileError as error:
                failures.append({"path": entry["path"], "message": str(error), "actual": getattr(error, "actual", {})})
        return {"tool": name, "status": "FAILED" if failures else "PASSED", "results": failures}
    repository.receive(workspace)
    files = [name for name in workspace.inventory() if PurePosixPath(name).suffix in {".html", ".css", ".ts", ".tsx", ".json"}]
    if name == "autofix":
        protected = managed_source_paths(progress.state)
        files = [path for path in files if path not in protected]
    with TemporaryDirectory(prefix="technical-tools-", dir=workspace.root) as temporary:
        script = Path(temporary) / "command.py"
        script.write_bytes(Path(__file__).with_name("technical_cleanup_command.py").read_bytes())
        script.chmod(0o600)
        request = Path(str(script) + ".json")
        request.write_text(
            json.dumps(
                {
                    "site": "all_websites/" + repository.slug,
                    "tool": name,
                    "files": ["all_websites/" + repository.slug + "/" + path for path in files],
                }
            )
        )
        request.chmod(0o600)
        run_command(["just", "manual-python", str(script)], repository.root, repository.environment, timeout=300)
        result = read_formatted_response(Path(str(request) + ".result"))
    repository.check_scope()
    observed = {}
    for path in repository.site.rglob("*"):
        if path.is_symlink() or not path.is_file() and not path.is_dir():
            raise ValueError("Technisches Prüfwerkzeug hat unzulässige Website-Dateien hinterlassen")
        if path.is_file():
            observed[path.relative_to(repository.site).as_posix()] = path.read_bytes()
    expected = workspace.files()
    if name == "autofix":
        if observed.keys() != expected.keys() or any(observed[path] != expected[path] for path in expected.keys() - set(files)):
            raise ValueError("Automatische Korrektur hat Dateien außerhalb ihres festgelegten Umfangs verändert")
    elif observed != expected:
        raise ValueError("Technisches Prüfwerkzeug hat den eingefrorenen Website-Stand verändert")
    if result.get("tool") != name or result.get("status") not in {"PASSED", "FAILED"} or not isinstance(result.get("results"), list):
        raise ValueError("Technisches Prüfwerkzeug hat keinen vollständigen strukturierten Befund geliefert")
    if name == "formatting":
        try:
            verify_prepared_text_files(progress.state, workspace)
        except AgentFileError as error:
            result["status"] = "FAILED"
            result["results"].append({"path": "Vorbereitete Module", "message": str(error)})
    return result
