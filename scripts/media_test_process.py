import hashlib
import importlib
import json
import os
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from coverage import Coverage


def main():
    supplied = json.load(sys.stdin)
    binaries = ["ffmpeg", "ffprobe", "pdfinfo", "pdftotext", "pdftoppm"]
    paths = {name: shutil.which(name) for name in binaries}
    if not all(paths.values()):
        raise RuntimeError("Tatsächliche PDF-/Video-Werkzeuge fehlen")
    os.environ.clear()
    os.environ.update(PATH=os.pathsep.join({str(Path(path).parent) for path in paths.values()}) + os.pathsep + os.defpath, LANG="C.UTF-8", TZ="UTC")
    for name, digest in supplied["app_sources"].items():
        if hashlib.sha256(Path(name).read_bytes()).hexdigest() != digest:
            raise RuntimeError("Medienprüfung braucht den aktuellen Anwendungscode: just dev-up")
    versions = {}
    for name, path in paths.items():
        result = subprocess.run([path, "-version" if name.startswith("ff") else "-v"], text=True, capture_output=True, check=True, timeout=10)
        versions[name] = (result.stdout + result.stderr).splitlines()[0]
    with TemporaryDirectory(prefix="dashboard-media-tests-") as location:
        root = Path(location)
        for name, source in supplied["test_sources"].items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source)
        sys.path.insert(0, str(root))
        coverage = Coverage(branch=True, source=["app"], omit=["app/test_cases/*"], config_file=False, data_file=str(root / ".coverage"))
        coverage.start()
        from app.unit_result import DetailedResult

        checks = []
        for name in ["integration.media_documents", "integration.media_video", "integration.media_limits"]:
            suite = unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(name))
            for group in suite:
                for case in group:
                    coverage.switch_context(case.id())
                    result = DetailedResult()
                    started = time.monotonic()
                    case.run(result)
                    complete = result.testsRun == 1 and result.wasSuccessful() and not result.skipped and not result.expectedFailures
                    status = "PASSED" if complete else "FAILED"
                    checks.append(
                        {
                            "id": case.id(),
                            "status": status,
                            "duration_ms": round((time.monotonic() - started) * 1000),
                            "cases": result.cases,
                            "errors": [item[1] for item in result.failures + result.errors],
                        }
                    )
        coverage.stop()
        coverage.save()
        coverage.json_report(outfile=str(root / "coverage.json"), show_contexts=True)
        report = {
            "classification": "INTEGRATION_WITH_REAL_PDF_VIDEO_TOOLS",
            "status": "PASSED" if checks and all(check["status"] == "PASSED" for check in checks) else "FAILED",
            "checks": checks,
            "tools": versions,
            "test_sources": {name: hashlib.sha256(source.encode()).hexdigest() for name, source in supplied["test_sources"].items()},
            "app_sources": supplied["app_sources"],
            "python": sys.version.split()[0],
            "service_environment_inherited": False,
            "coverage": json.loads((root / "coverage.json").read_text()),
        }
        print(json.dumps(report))


if __name__ == "__main__":
    main()
