import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    source = "test-sources/websites"
    entry = subprocess.check_output(["git", "ls-files", "--stage", "--", source], text=True).split()
    if len(entry) != 4 or entry[0] != "160000" or not re.fullmatch(r"[0-9a-f]{40}", entry[1]):
        raise SystemExit("Fest versionierte eigene Website-Testquelle fehlt")
    expected = entry[1]
    subprocess.run(["git", "submodule", "update", "--init", "--checkout", "--", source], check=True)
    entries = subprocess.check_output(["git", "-C", source, "ls-tree", "-r", expected, "scripts"], text=True).splitlines()
    files = {}
    parent = Path(".test-assets")
    parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=parent, prefix=".websites-") as temporary:
        destination = Path(temporary)
        for record in entries:
            mode, kind, _, path = record.split()
            if mode != "100644" or kind != "blob" or not re.fullmatch(r"scripts/[a-z_-]+\.(?:py|ts)", path):
                raise SystemExit("Website-Testquelle enthält unerwartete Skriptdateien")
            content = subprocess.check_output(["git", "-C", source, "show", expected + ":" + path])
            if len(content) > 1024 * 1024:
                raise SystemExit("Website-Testquelldatei überschreitet die Größenbegrenzung")
            target = destination / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            files[path] = hashlib.sha256(content).hexdigest()
        if not files:
            raise SystemExit("Website-Skriptquelle ist leer")
        manifest = {"repository": "website-organization/bievjucs-websites", "commit": expected, "files": files}
        (destination / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2))
        target = parent / "websites"
        if target.exists():
            shutil.rmtree(target)
        destination.rename(target)
    print(json.dumps({"repository": manifest["repository"], "commit": expected, "files": len(files)}))


if __name__ == "__main__":
    main()
