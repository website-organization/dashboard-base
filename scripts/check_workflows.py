import hashlib
import io
import subprocess
import tarfile
import urllib.request
from pathlib import Path

version = "1.7.7"
checksum = "023070a287cd8cccd71515fedc843f1985bf96c436b7effaecce67290e7e0757"
binary = Path(".local") / f"actionlint-{version}"
if not binary.exists():
    url = f"https://github.com/rhysd/actionlint/releases/download/v{version}/actionlint_{version}_linux_amd64.tar.gz"
    with urllib.request.urlopen(url, timeout=60) as response:
        archive = response.read()
    if hashlib.sha256(archive).hexdigest() != checksum:
        raise SystemExit("Actionlint-Prüfsumme stimmt nicht")
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
        content = package.extractfile("actionlint")
        if content is None:
            raise SystemExit("Actionlint-Binary fehlt")
        binary.parent.mkdir(exist_ok=True)
        binary.write_bytes(content.read())
        binary.chmod(0o755)
subprocess.run([str(binary.resolve()), "-color"], check=True)
