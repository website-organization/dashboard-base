import hashlib
import importlib
import json
import re
import sys
from pathlib import Path


def controller_source():
    root = Path(__file__).resolve().parent.parent
    candidates = [root / ".test-assets/controller", root / "controller-test-source"]
    directory = next((path for path in candidates if (path / "manifest.json").is_file()), None)
    if directory is None:
        raise RuntimeError("Versionierte Hosting-Testquelle fehlt; just prepare-controller-tests ausführen")
    manifest = json.loads((directory / "manifest.json").read_text())
    if manifest.get("repository") != "website-organization/bievjucs-websites-devops" or not re.fullmatch(r"[0-9a-f]{40}", manifest.get("commit", "")):
        raise RuntimeError("Hosting-Testquelle besitzt keine eindeutige Quellversion")
    files = manifest.get("files")
    if not isinstance(files, dict) or not files or {path.name for path in directory.glob("*.py")} != set(files):
        raise RuntimeError("Hosting-Testquelle ist unvollständig")
    for name, digest in files.items():
        path = directory / name
        if not re.fullmatch(r"[a-z_]+\.py", name) or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError("Hosting-Testquelle stimmt nicht mit dem geprüften Commit überein")
    return directory, manifest


def controller_module(name):
    directory, manifest = controller_source()
    if name + ".py" not in manifest["files"]:
        raise ValueError("Controllerdatei gehört nicht zur eingecheckten Testquelle")
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
    module = importlib.import_module(name)
    if Path(module.__file__).resolve().parent != directory.resolve():
        raise RuntimeError("Controllerimport verweist auf eine andere Quellversion")
    return module
