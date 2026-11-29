import subprocess
import sys
from pathlib import Path

source = Path(sys.argv[1]).read_bytes()
command = ["docker", "compose", "-f", "compose.dev.yml", "exec", "-T", "--user", "dashboard", "flask", "python", "-", *sys.argv[2:]]
raise SystemExit(subprocess.run(command, input=source).returncode)
