import json
from pathlib import Path
from tempfile import TemporaryDirectory

from app.prepared_text_formatter import read_formatted_response
from app.runner_commands import run_command
from app.website_project_files import validate_project_imports
from app.website_project_template import check_project_configuration


class WebsiteProjectRepository:
    independent = True

    def __init__(self, workspace, environment):
        self.workspace = workspace
        self.root = workspace.site
        self.site = workspace.site
        self.slug = workspace.slug
        self.environment = environment

    def prepare(self):
        check_project_configuration(self.root)
        lockfile = self.root / "package-lock.json"
        if not lockfile.is_file():
            run_command(["just", "prepare-lockfile"], self.root, self.environment, 300)
        if not (self.root / "node_modules/.package-lock.json").is_file():
            run_command(["just", "setup"], self.root, self.environment, 300)
        self.check_scope()

    def check_scope(self):
        check_project_configuration(self.root)
        validate_project_imports(self.root)

    def receive(self, workspace):
        if workspace.site != self.site:
            raise ValueError("Website-Verarbeitung muss denselben dauerhaften Arbeitsordner verwenden")
        self.check_scope()

    def command(self, name):
        commands = {"lint": "lint", "typescript": "typecheck", "formatting": "format-check", "bounds": "file-limits", "autofix": "fix"}
        with TemporaryDirectory(prefix="project-tools-", dir=self.workspace.root) as temporary:
            script = Path(temporary) / "command.py"
            script.write_bytes(Path(__file__).with_name("website_project_tool.py").read_bytes())
            script.chmod(0o600)
            request = Path(str(script) + ".json")
            request.write_text(json.dumps({"tool": name, "command": ["just", commands[name]]}))
            request.chmod(0o600)
            run_command(["just", "manual-python", str(script)], self.root, self.environment, 300)
            result = read_formatted_response(Path(str(request) + ".result"))
        self.check_scope()
        return result
