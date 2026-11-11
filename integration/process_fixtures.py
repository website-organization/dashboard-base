import json
import os
import signal
import sys
import time
import unittest
from contextlib import suppress
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import indent

from app.runner_commands import command_environment, run_command


class NativeProcessCase(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix="own-runner-process-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.home = self.directory / "own-home"
        self.home.mkdir(mode=0o700)
        self.environment = command_environment(self.home)

    def python(self, program, timeout=10):
        return run_command([sys.executable, "-c", program], self.directory, self.environment, timeout=timeout)

    def interrupted(self, setup, operation):
        program = (
            "import json,os,signal,sys,threading\nfrom pathlib import Path\n"
            f"sys.path.insert(0,{str(Path.cwd())!r})\n" + setup + "\n"
            "threading.Timer(2,lambda:os.kill(os.getpid(),signal.SIGINT)).start()\n"
            "try:\n" + indent(operation, " ") + "\n"
            "except KeyboardInterrupt:print(json.dumps({'status':'INTERRUPTED'}))\n"
        )
        self.assertEqual(json.loads(self.python(program)), {"status": "INTERRUPTED"})

    def running(self, identifier):
        try:
            state = Path(f"/proc/{identifier}/stat").read_text().split(")", 1)[1].split()[0]
            return state != "Z"
        except FileNotFoundError:
            return False

    def own_children(self, path):
        value = json.loads(path.read_text())
        self.assertEqual(value["directory"], str(self.directory))
        self.assertEqual(value["group"], value["parent"])
        self.assertNotEqual(value["group"], os.getpgrp())

        def cleanup():
            with suppress(ProcessLookupError):
                os.killpg(value["group"], signal.SIGKILL)

        self.addCleanup(cleanup)
        deadline = time.monotonic() + 2
        while any(self.running(value[key]) for key in ["parent", "child"]) and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertFalse(self.running(value["parent"]))
        self.assertFalse(self.running(value["child"]))


def descendant_program():
    return (
        "import json,os,pathlib,subprocess,sys,time\n"
        'child=subprocess.Popen([sys.executable,"-c","import time;time.sleep(60)"])\n'
        'value={"parent":os.getpid(),"child":child.pid,"group":os.getpgrp(),"directory":os.getcwd()}\n'
        'pathlib.Path("own-children.json").write_text(json.dumps(value))\n'
        "time.sleep(60)\n"
    )
