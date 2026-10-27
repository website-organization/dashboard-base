import os
import subprocess
import sys
from pathlib import Path

environment = os.environ.copy()
environment["PYTHONPATH"] = str(Path.cwd()) + os.pathsep + environment.get("PYTHONPATH", "")
for line in Path(".local/dev.env").read_text().splitlines():
    name, value = line.split("=", 1)
    environment[name] = value
environment["MASTER_KEY_FILE"] = str(Path(".local/master-key").resolve())
raise SystemExit(subprocess.run(sys.argv[1:], env=environment).returncode)
