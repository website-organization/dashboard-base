import hashlib
import shutil
import subprocess
import urllib.request
from pathlib import Path

from bundle_openapi import bundle_openapi

version = "7.16.0"
checksum = "6999b18cece5b58f5d5b246fef5a43bdf61239491c4f0ed6513214e0f6e8464b"
directory = Path(".local")
directory.mkdir(exist_ok=True)
generator = directory / f"openapi-generator-{version}.jar"
if not generator.exists():
    address = f"https://repo.maven.apache.org/maven2/org/openapitools/openapi-generator-cli/{version}/openapi-generator-cli-{version}.jar"
    with urllib.request.urlopen(address, timeout=60) as response, generator.open("wb") as output:
        shutil.copyfileobj(response, output)
if hashlib.sha256(generator.read_bytes()).hexdigest() != checksum:
    raise SystemExit("OpenAPI-Generator-Prüfsumme stimmt nicht")
command = ["java", "-jar", str(generator)]
subprocess.run([*command, "validate", "-i", "openapi/openapi.yml"], check=True)
bundled = directory / "openapi-bundled.yml"
bundle_openapi(Path("openapi/openapi.yml"), bundled)
subprocess.run([*command, "validate", "-i", str(bundled)], check=True)
for frontend in ["admin", "freelancer"]:
    destination = Path("frontends") / frontend / "generated"
    staging = directory / f"generated-{frontend}"
    if staging.exists():
        shutil.rmtree(staging)
    properties = "models,apis,supportingFiles=runtime.ts,apiDocs=false,modelDocs=false,apiTests=false,modelTests=false"
    subprocess.run(
        [*command, "generate", "-i", str(bundled), "-c", "openapi/generator.yml", "-o", str(staging), "--global-property", properties], check=True
    )
    subprocess.run(["node_modules/.bin/prettier", "--ignore-path", "/dev/null", "--write", str(staging / "**/*.ts")], check=True)
    files = list(staging.rglob("*.ts"))
    for path in files:
        lines = path.read_text().splitlines()
        if len(lines) > 150 or any(len(line) > 150 for line in lines):
            raise SystemExit(f"Generierte Dateigrenze verletzt: {path}")
    expected = {path.relative_to(staging) for path in files}
    for path in destination.rglob("*.ts"):
        if path.relative_to(destination) not in expected:
            path.unlink()
    for path in files:
        target = destination / path.relative_to(staging)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
