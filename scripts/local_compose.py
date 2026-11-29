import os
import subprocess
import sys
from pathlib import Path

command = ["docker", "compose", "-f", "compose.dev.yml"]
overlay = Path(".local/compose.runner.yml")
if overlay.exists():
    if overlay.is_symlink() or not overlay.is_file() or overlay.stat().st_uid != os.geteuid() or overlay.stat().st_mode & 0o077:
        raise ValueError("Lokale Runner-Konfiguration benötigt eine eigene private reguläre Datei")
    command.extend(["-f", str(overlay)])
raise SystemExit(subprocess.run([*command, *sys.argv[1:]]).returncode)
