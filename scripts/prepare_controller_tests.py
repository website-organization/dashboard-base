import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    source = "test-sources/hosting"
    entry = subprocess.check_output(["git", "ls-files", "--stage", "--", source], text=True).split()
    if len(entry) != 4 or entry[0] != "160000" or not re.fullmatch(r"[0-9a-f]{40}", entry[1]):
        raise SystemExit("Fest versionierte eigene Hosting-Testquelle fehlt")
    expected = entry[1]
    subprocess.run(["git", "submodule", "update", "--init", "--checkout", "--", source], check=True)
    actual = subprocess.check_output(["git", "-C", source, "rev-parse", "HEAD"], text=True).strip()
    if actual != expected:
        raise SystemExit("Hosting-Testquelle stimmt nicht mit dem eingecheckten Commit überein")
    entries = subprocess.check_output(["git", "-C", source, "ls-tree", "-r", "--name-only", expected, "controller"], text=True).splitlines()
    files = {}
    parent = Path(".test-assets")
    parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=parent, prefix=".controller-") as temporary:
        destination = Path(temporary)
        for path in entries:
            if not re.fullmatch(r"controller/[a-z_]+\.py", path):
                raise SystemExit("Hosting-Testquelle enthält unerwartete Controllerdateien")
            content = subprocess.check_output(["git", "-C", source, "show", expected + ":" + path])
            if len(content) > 1024 * 1024:
                raise SystemExit("Hosting-Testquelldatei überschreitet die Größenbegrenzung")
            name = Path(path).name
            (destination / name).write_bytes(content)
            files[name] = hashlib.sha256(content).hexdigest()
        if not files:
            raise SystemExit("Hosting-Controllerquelle ist leer")
        manifest = {"repository": "website-organization/bievjucs-websites-devops", "commit": expected, "files": files}
        (destination / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2))
        target = parent / "controller"
        if target.exists():
            shutil.rmtree(target)
        destination.rename(target)
    print(json.dumps({"repository": manifest["repository"], "commit": expected, "files": len(files)}))


if __name__ == "__main__":
    main()
