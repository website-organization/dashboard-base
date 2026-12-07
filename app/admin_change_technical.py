import json
from pathlib import Path
from tempfile import TemporaryDirectory

from app.prepared_text_formatter import read_formatted_response
from app.runner_commands import run_command


class ScopedChangeRepository:
    independent = True

    def __init__(self, repository, scope):
        self.repository = repository
        self.scope = scope
        self.workspace = repository.workspace
        self.root, self.site = repository.root, repository.site
        self.environment, self.slug = repository.environment, repository.slug

    def check_scope(self):
        self.repository.check_scope()

    def receive(self, workspace):
        self.repository.receive(workspace)

    def command(self, name):
        files = sorted(set(self.scope["files"]) | (self.workspace.inventory().keys() - set(self.scope["existing"])))
        existing = [path for path in files if (self.site / path).is_file()]
        typed = [path for path in existing if path.endswith((".ts", ".tsx"))]
        commands = []
        scripts = {"lint": "check-lint", "formatting": "check-format", "autofix": "fix-source", "bounds": "check-file-limits"}
        if name in scripts and existing:
            commands.append(["node_modules/.bin/tsx", "scripts/" + scripts[name] + ".ts"])
        results = []
        with TemporaryDirectory(prefix="admin-check-", dir=self.workspace.root) as temporary:
            scope_path = Path(temporary) / "scope.json"
            scope_path.write_text(json.dumps(existing))
            environment = {**self.environment, "WEBSITE_CHECK_FILES": str(scope_path)}
            if name == "typescript" and typed:
                script = Path(temporary) / "check-types.py"
                script.write_bytes(Path(__file__).with_name("admin_change_type_check.py").read_bytes())
                Path(str(script) + ".json").write_text(json.dumps(typed))
                commands.append(["python3", str(script)])
            for index, command in enumerate(commands):
                script = Path(temporary) / f"command-{index}.py"
                script.write_bytes(Path(__file__).with_name("website_project_tool.py").read_bytes())
                request = Path(str(script) + ".json")
                request.write_text(json.dumps({"tool": name, "command": command}))
                run_command(["just", "manual-python", str(script)], self.root, environment, 300)
                results.extend(read_formatted_response(Path(str(request) + ".result"))["results"])
        self.check_scope()
        failed = any(entry.get("returncode", 0) != 0 or entry.get("message") for entry in results)
        return {"tool": name, "status": "FAILED" if failed else "PASSED", "results": results, "files": files}
