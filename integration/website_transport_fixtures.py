import json
import os
import shutil
import subprocess
import sys
from uuid import uuid4

from integration.website_shared_process_fixtures import WebsiteProcessCase

transport_program = """
import json,os,runpy,sys
from pathlib import Path
from coverage import Coverage
script,data,context,mode=sys.argv[1:5]
sys.argv=sys.argv[5:]
sys.path.insert(0,str(Path(script).parent))
coverage=Coverage(branch=True,source=[str(Path(script).parent)],config_file=False,data_file=data,context=context)
original=os.replace
original_fstat=os.fstat
coverage.start()
try:
 if mode=='replace-failure':
  def failed_replace(*arguments,**options):raise OSError('Own controlled credential replacement failed')
  os.replace=failed_replace
 if mode=='growing-source':
  def grow_after_stat(descriptor):
   details=original_fstat(descriptor)
   target=Path(os.environ['OWN_GROW_CREDENTIAL'])
   if details.st_ino==target.stat().st_ino:
    with target.open('ab') as output:output.write(b'X')
   return details
  os.fstat=grow_after_stat
 namespace=runpy.run_path(script,run_name='__main__')
 if mode in {'connection','replace-failure','growing-source'}:print(json.dumps(namespace['connection']()))
finally:
 os.replace=original
 os.fstat=original_fstat
 coverage.stop()
 coverage.save()
"""


class WebsiteTransportCase(WebsiteProcessCase):
    def setUp(self):
        super().setUp()
        self.binary = self.root / "own-bin"
        self.binary.mkdir()
        self.capture = self.root / "own-transport"
        self.capture.mkdir()
        executable = self.binary / "ssh"
        executable.write_text(
            f"#!{sys.executable}\n"
            "import json,os,sys\nfrom pathlib import Path\n"
            "root=Path(os.environ['OWN_TRANSPORT_CAPTURE'])\n"
            "(root/'arguments.json').write_text(json.dumps(sys.argv[1:]))\n"
            "(root/'payload.tgz').write_bytes(sys.stdin.buffer.read())\n"
            "raise SystemExit(int(os.environ.get('OWN_TRANSPORT_STATUS','0')))\n"
        )
        executable.chmod(0o700)
        bundle = self.workspace / "scripts"
        bundle.mkdir()
        for name in ["storage.py", "publish.py", "delete_published.py", "purge_demo.py"]:
            shutil.copy2(self.scripts / name, bundle / name)

    def transport(self, arguments=(), mode="connection", values=None, workspace=None, success=True):
        script = self.scripts / ("remote.py" if mode in {"connection", "replace-failure", "growing-source"} else "remote_release.py")
        environment = {
            "PATH": str(self.binary) + os.pathsep + os.defpath,
            "LANG": "C.UTF-8",
            "WEBSITES_SSH_HOST": "own.example.invalid",
            "WEBSITES_SSH_USER": "own_publisher",
            "WEBSITES_SSH_KEY": "OWN-INERT-NOT-A-PRIVATE-KEY",
            "WEBSITES_SSH_HOST_KEYS": "OWN-INERT-NOT-A-HOST-KEY",
            "OWN_TRANSPORT_CAPTURE": str(self.capture),
        }
        for name, value in (values or {}).items():
            if value is None:
                environment.pop(name, None)
            else:
                environment[name] = str(value)
        command = [sys.executable, "-c", transport_program, str(script), str(self.coverage / (".coverage." + uuid4().hex))]
        command += [self.id(), mode, str(script), *map(str, arguments)]
        child = subprocess.Popen(
            command,
            cwd=workspace or self.workspace,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.children.append(child)
        output, error = self.finish(child, success)
        self.assertNotIn("OWN-INERT", output + error)
        return output, error

    def connection(self, values=None):
        output, _ = self.transport(values=values)
        return json.loads(output)
