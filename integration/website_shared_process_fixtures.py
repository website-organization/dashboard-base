import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from app.website_test_source import website_source, website_storage

child_program = """
import os,runpy,sys
from pathlib import Path
from coverage import Coverage
script,data,context,mode,marker=sys.argv[1:6]
sys.argv=sys.argv[6:]
sys.path.insert(0,str(Path(script).parent))
coverage=Coverage(branch=True,source=[str(Path(script).parent)],config_file=False,data_file=data,context=context)
coverage.start()
try:
 if mode=='switch-failure':
  original=os.replace
  def replace(source,destination):
   if Path(destination).name=='current':raise OSError('Own controlled current-switch failure')
   return original(source,destination)
  os.replace=replace
 if mode=='copy-corruption':
  import shutil
  original=shutil.copytree
  def copy(source,destination):
   original(source,destination)
   (Path(destination)/'index.html').write_text('Own controlled incomplete transfer')
  shutil.copytree=copy
 if mode=='observe-lock':
  import storage
  original=storage.site_lock
  def observed(root,slug):
   Path(marker).write_text('Own lock attempt reached')
   return original(root,slug)
  storage.site_lock=observed
 runpy.run_path(script,run_name='__main__')
finally:
 coverage.stop()
 coverage.save()
"""


class WebsiteProcessCase(unittest.TestCase):
    def setUp(self):
        directory, self.manifest = website_source()
        self.scripts = directory / "scripts"
        self.storage_rules = website_storage()
        self.temporary = tempfile.TemporaryDirectory(prefix="own-website-cli-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        self.store = self.root / "store"
        self.store.mkdir()
        self.children = []
        self.addCleanup(self.stop_children)
        self.coverage = Path(".local/test-reports/process/website-children").resolve()
        self.coverage.mkdir(parents=True, exist_ok=True)
        self.foreign = self.store / "own-unrelated-site"
        self.foreign.mkdir()
        (self.foreign / "index.html").write_bytes(b"Own unrelated website must remain identical")
        self.foreign_before = self.storage_rules.digest_tree(self.foreign)

    def stop_children(self):
        for child in self.children:
            if child.poll() is None:
                child.terminate()
                try:
                    child.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.communicate(timeout=5)

    def artifact(self, slug="own-site", version="a" * 40, sequence=7, content=b"Own page", workspace=None):
        workspace = workspace or self.workspace
        source = workspace / "dist" / slug
        source.mkdir(parents=True, exist_ok=True)
        (source / "index.html").write_bytes(content)
        (source / ".website-release.json").write_text(
            json.dumps({"version": 1, "slug": slug, "commit": version, "sequence": sequence, "source_tree": "b" * 40})
        )
        return source

    def launch(self, script, arguments, workspace=None, mode="direct", marker=None):
        self.assertIn(script, ["publish.py", "delete_published.py", "purge_demo.py"])
        path = self.scripts / script
        command = [sys.executable, "-c", child_program, str(path), str(self.coverage / (".coverage." + uuid4().hex))]
        command += [self.id(), mode, str(marker or self.root / "own-marker"), str(path), *map(str, arguments)]
        child = subprocess.Popen(
            command,
            cwd=workspace or self.workspace,
            env={"PATH": os.defpath, "LANG": "C.UTF-8", "TZ": "UTC"},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.children.append(child)
        return child

    def finish(self, child, success=True):
        output, error = child.communicate(timeout=20)
        if success:
            self.assertEqual(child.returncode, 0, error.decode(errors="replace"))
        else:
            self.assertNotEqual(child.returncode, 0, "Own invalid operation unexpectedly succeeded")
        self.assertEqual(self.storage_rules.digest_tree(self.foreign), self.foreign_before)
        return output.decode(), error.decode()

    def publish(self, version="a" * 40, sequence=7, slug="own-site", workspace=None, success=True, mode="direct"):
        return self.finish(self.launch("publish.py", [slug, version, self.store, sequence], workspace, mode), success)

    def active(self, slug="own-site"):
        return self.storage_rules.active_release(self.store / slug)

    def assert_no_partial_files(self, slug="own-site"):
        site = self.store / slug
        self.assertEqual(list(site.glob(".current-*")), [])
        self.assertEqual(list((site / "releases").glob(".upload-*")), [])
