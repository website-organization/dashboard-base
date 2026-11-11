import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from app.agent_workspace import AgentWorkspace

mebibyte = 1024 * 1024


class WorkspaceCase(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix="own-agent-workspace-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.workspace = AgentWorkspace(self.directory / "workspace", "own-site")
        self.write("index.html", b"Own index")

    def write(self, name, content):
        target = self.workspace.site / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return target

    def change(self, files=None, deleted=None):
        return {"files": [{"path": name, "content": value} for name, value in (files or {}).items()], "delete": deleted or []}
