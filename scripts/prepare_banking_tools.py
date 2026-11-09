import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path


def prepare_banking_tools(destination):
    packages = json.loads((Path(__file__).resolve().parents[1] / "banking-tools.json").read_text())
    environment = dict(os.environ, PATH=f"{destination}/bin:" + os.environ["PATH"], LD_LIBRARY_PATH=f"{destination}/lib")
    environment["PKG_CONFIG_PATH"] = f"{destination}/lib/pkgconfig"
    for name, package in packages.items():
        with urllib.request.urlopen(package["url"], timeout=60) as response:
            content = response.read(32 * 1024 * 1024 + 1)
        if len(content) > 32 * 1024 * 1024 or hashlib.sha256(content).hexdigest() != package["sha256"]:
            raise RuntimeError("Banking-Quellarchiv hat nicht die festgelegte Prüfsumme")
        with tempfile.TemporaryDirectory(prefix="banking-build-") as temporary:
            with tarfile.open(fileobj=io.BytesIO(content), mode="r:gz") as archive:
                archive.extractall(temporary, filter="data")
            source = Path(temporary) / f"{name}-{package['version']}"
            patches = Path(__file__).resolve().parents[1] / "patches"
            for patch_name in package.get("patches", []):
                patch = patches / patch_name
                subprocess.run(["patch", "--batch", "--forward", "--fuzz=0", "-p1", "-i", str(patch)], cwd=source, check=True, timeout=30)
            subprocess.run(["./configure", f"--prefix={destination}", *package["options"]], cwd=source, env=environment, check=True, timeout=180)
            subprocess.run(["make", "-j2"], cwd=source, env=environment, check=True, timeout=900)
            subprocess.run(["make", "install"], cwd=source, env=environment, check=True, timeout=180)
    print("Gepinnte AqBanking-Laufzeit gebaut; keine Bankkonfiguration oder Zugangsdaten übertragen.")


if __name__ == "__main__":
    prepare_banking_tools(Path(sys.argv[1]).resolve())
