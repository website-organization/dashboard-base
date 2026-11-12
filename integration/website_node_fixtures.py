import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from app.website_test_source import website_source


class WebsiteNodeCase(unittest.TestCase):
    def setUp(self):
        directory, self.manifest = website_source()
        self.scripts = directory / "scripts"
        self.node = shutil.which("node")
        self.assertIsNotNone(self.node)
        self.assertEqual(subprocess.check_output([self.node, "--version"], text=True).strip(), "v" + Path(".nvmrc").read_text().strip())
        self.loader = Path("node_modules/tsx/dist/loader.mjs").resolve()
        self.assertTrue(self.loader.is_file())
        temporary = tempfile.TemporaryDirectory(prefix="own-website-node-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.workspace = self.root / "repository"
        self.workspace.mkdir()
        self.home = self.root / "own-home"
        self.home.mkdir(mode=0o700)
        self.v8 = Path(".local/test-reports/process/website-v8") / hashlib.sha256(self.id().encode()).hexdigest()
        self.v8 = self.v8.resolve()
        self.v8.mkdir(parents=True, exist_ok=True)
        (self.v8 / "context.txt").write_text(self.id())
        self.environment = {
            "PATH": os.defpath,
            "HOME": str(self.home),
            "LANG": "C.UTF-8",
            "TZ": "UTC",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "NODE_V8_COVERAGE": str(self.v8),
        }
        for name in self.manifest["files"]:
            source = directory / name
            target = self.workspace / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read_bytes())
        self.write(".gitignore", "node_modules\ndist\n")
        self.write("package.json", '{"type":"module"}\n')
        self.write("tsconfig.json", '{"compilerOptions":{"moduleResolution":"Bundler"}}\n')
        self.git("init", "--initial-branch=main")
        self.git("config", "user.name", "Own isolated website test")
        self.git("config", "user.email", "own@example.invalid")

    def write(self, name, content):
        path = (self.workspace / name).resolve()
        self.assertIn(self.workspace, path.parents)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def git(self, *arguments, directory=None):
        return subprocess.check_output(
            ["git", *arguments], cwd=directory or self.workspace, env=self.environment, stdin=subprocess.DEVNULL, text=True, stderr=subprocess.PIPE
        ).strip()

    def commit(self):
        self.git("add", "--all")
        self.git("commit", "-m", "Own isolated fixture revision")
        return self.git("rev-parse", "HEAD")

    def site(self, slug):
        self.write(f"all_websites/{slug}/index.html", '<html><script src="./main.ts"></script><link href="./style.css"></html>\n')
        self.write(f"all_websites/{slug}/main.ts", 'export const ownWebsite = "' + slug + '";\n')
        self.write(f"all_websites/{slug}/style.css", "body { color: black; }\n")

    def node_cli(self, script, *arguments, success=True, directory=None, environment=None):
        self.assertIn(script, ["affected.ts", "release-sequence.ts", "site.ts"])
        result = subprocess.run(
            [self.node, "--import", str(self.loader), str(self.scripts / script), *arguments],
            cwd=directory or self.workspace,
            env={**self.environment, **(environment or {})},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout if success else result.stderr

    def selection(self, before, after, expected):
        result = json.loads(self.node_cli("affected.ts", before, after))
        self.assertIsInstance(result, list)
        self.assertEqual(sorted(result), sorted(expected))
        self.assertEqual(len(result), len(set(result)))
        self.assertEqual(self.git("status", "--porcelain"), "")
