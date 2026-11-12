import hashlib
import importlib.util
import json
import re
from pathlib import Path


def read_website_source(directory):
    path = directory / "manifest.json"
    scripts = directory / "scripts"
    if directory.is_symlink() or scripts.is_symlink() or path.is_symlink() or not path.is_file() or path.stat().st_size > 65536:
        raise RuntimeError("Versionierte Website-Testquelle fehlt oder ist ungültig")
    manifest = json.loads(path.read_text())
    if not isinstance(manifest, dict) or set(manifest) != {"repository", "commit", "files"}:
        raise RuntimeError("Website-Testquelle besitzt keinen vollständigen Nachweis")
    if manifest["repository"] != "website-organization/bievjucs-websites" or not isinstance(manifest["commit"], str):
        raise RuntimeError("Website-Testquelle besitzt keine eindeutige Quellversion")
    if not re.fullmatch(r"[0-9a-f]{40}", manifest["commit"]):
        raise RuntimeError("Website-Testquelle besitzt keine gültige Commitversion")
    files = manifest["files"]
    if not isinstance(files, dict) or not files:
        raise RuntimeError("Website-Testquelle ist leer")
    if {str(path.relative_to(directory)) for path in scripts.iterdir() if path.is_file() or path.is_symlink()} != set(files):
        raise RuntimeError("Website-Testquelle ist unvollständig")
    for name, digest in files.items():
        if not re.fullmatch(r"scripts/[a-z_-]+\.(?:py|ts)", name) or not isinstance(digest, str):
            raise RuntimeError("Website-Testquelle enthält unbekannte Dateien")
        source = directory / name
        if source.is_symlink() or not re.fullmatch(r"[0-9a-f]{64}", digest) or source.stat().st_size > 1024 * 1024:
            raise RuntimeError("Website-Testquelldatei ist ungültig")
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise RuntimeError("Website-Testquelle stimmt nicht mit der geprüften Version überein")
    return directory, manifest


def website_source():
    root = Path(__file__).resolve().parent.parent
    candidates = [root / ".test-assets/websites", root / "website-test-source"]
    directory = next((path for path in candidates if (path / "manifest.json").is_file()), None)
    if directory is None:
        raise RuntimeError("Versionierte Website-Testquelle fehlt; just prepare-website-tests ausführen")
    return read_website_source(directory)


def website_storage():
    directory, _ = website_source()
    specification = importlib.util.spec_from_file_location("website_shared_storage", directory / "scripts/storage.py")
    if specification is None or specification.loader is None:
        raise RuntimeError("Website-Speicherregeln können nicht geladen werden")
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module
