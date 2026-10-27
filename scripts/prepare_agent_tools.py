import hashlib
import io
import json
import platform
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path


def version_matches(binary, version):
    if not binary.is_file():
        return False
    try:
        result = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and result.stdout.strip().rsplit(" ", 1)[-1] == version


def prepare_tools(directory, versions):
    if sys.platform != "linux" or platform.machine() not in {"x86_64", "amd64"}:
        raise SystemExit("Die konfigurierte Runner-Laufzeit benötigt Linux x86_64")
    directory.mkdir(parents=True, exist_ok=True)
    binaries = directory / "bin"
    binaries.mkdir(exist_ok=True)
    just = binaries / "just"
    if not version_matches(just, versions["just_version"]):
        version = versions["just_version"]
        url = f"https://github.com/casey/just/releases/download/{version}/just-{version}-x86_64-unknown-linux-musl.tar.gz"
        with urllib.request.urlopen(url, timeout=60) as response:
            archive = response.read(64 * 1024 * 1024 + 1)
        if hashlib.sha256(archive).hexdigest() != versions["just_sha256"]:
            raise SystemExit("Just-Archiv hat nicht die festgelegte SHA-256-Prüfsumme")
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
            member = package.getmember("just")
            if not member.isfile() or member.size > 50 * 1024 * 1024:
                raise SystemExit("Just-Archiv enthält keine begrenzte reguläre Programmdatei")
            content = package.extractfile(member)
            if content is None:
                raise SystemExit("Just-Programm fehlt im Archiv")
            just.write_bytes(content.read())
            just.chmod(0o755)
    codex = binaries / "codex"
    if not version_matches(codex, versions["codex_version"]):
        subprocess.run(
            [
                "npm",
                "install",
                "--prefix",
                str(directory),
                "--no-save",
                "--package-lock=false",
                "--ignore-scripts",
                "--no-audit",
                "--no-fund",
                f"@openai/codex@{versions['codex_version']}",
            ],
            check=True,
            timeout=180,
        )
        codex.unlink(missing_ok=True)
        codex.symlink_to("../node_modules/.bin/codex")
    if not version_matches(just, versions["just_version"]) or not version_matches(codex, versions["codex_version"]):
        raise SystemExit("Installierte Runner-Werkzeuge haben nicht die festgelegten Versionen")
    print(f"Runner-Werkzeuge geprüft: Just {versions['just_version']}, Codex {versions['codex_version']}; keine Anmeldung übertragen.")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    destination = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else root / ".local" / "runner-tools"
    prepare_tools(destination, json.loads((root / "runner-tools.json").read_text()))
