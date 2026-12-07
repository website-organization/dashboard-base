import json
from pathlib import Path
from tempfile import TemporaryDirectory

from app.agent_files import AgentFileError, website_text
from app.prepared_text_formatter import read_formatted_response
from app.runner_commands import command_environment, run_command


def validate_admin_text(path):
    content = path.read_text()
    website_text(content)
    lines = content.splitlines()
    longest = max(map(len, lines), default=0)
    if len(lines) > 150 or longest > 150:
        raise AgentFileError(f"Dateigrenzen verletzt: {len(lines)} Zeilen, längste Zeile {longest} Zeichen; jeweils maximal 150", path.name)


def validate_admin_goal_syntax(workspace, names):
    typed = [name for name in names if name.endswith((".ts", ".tsx")) and not name.endswith(".d.ts") and (workspace.site / name).is_file()]
    if not typed:
        return "Keine geänderten TypeScript-Dateien"
    with TemporaryDirectory(prefix="admin-goal-check-", dir=workspace.root) as temporary:
        script = Path(temporary) / "check.py"
        script.write_bytes(Path(__file__).with_name("admin_change_goal_check.py").read_bytes())
        request = Path(str(script) + ".json")
        request.write_text(json.dumps(typed))
        run_command(["just", "manual-python", str(script)], workspace.site, command_environment(workspace.site), 300)
        result = read_formatted_response(Path(str(request) + ".result"))
        if result["status"] != "PASSED":
            raise AgentFileError("TypeScript-Syntaxfehler: " + result["output"])
        return result["output"] or "TypeScript-Syntax der geänderten Dateien geprüft"
