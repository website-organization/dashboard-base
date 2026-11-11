import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from app.media_test_report import valid_media_report


def main():
    directory = Path(".local/test-reports/media")
    directory.mkdir(parents=True, exist_ok=True)
    status_path = directory / "report.json"
    started = time.monotonic()
    status_path.write_text(json.dumps({"status": "RUNNING", "classification": "INTEGRATION_WITH_REAL_PDF_VIDEO_TOOLS", "checks": []}))
    (directory / "coverage.json").unlink(missing_ok=True)
    sources = ["integration/media_fixtures.py", "integration/media_documents.py", "integration/media_video.py", "integration/media_limits.py"]
    app_sources = [
        "app/portal_documents.py",
        "app/document_process.py",
        "app/portal_uploads.py",
        "app/portal_video.py",
        "app/video_process.py",
        "app/media_formats.py",
        "app/media_svg.py",
    ]
    payload = {
        "test_sources": {name: Path(name).read_text() for name in sources},
        "app_sources": {name: hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in app_sources},
    }
    program = Path("scripts/media_test_process.py").read_text()
    native = all(shutil.which(name) for name in ["ffmpeg", "ffprobe", "pdfinfo", "pdftotext", "pdftoppm"])
    command = (
        [sys.executable, "-c", program]
        if native
        else [
            "docker",
            "compose",
            "-f",
            "compose.dev.yml",
            "exec",
            "-T",
            "flask",
            "python",
            "-c",
            program,
        ]
    )
    try:
        result = subprocess.run(command, input=json.dumps(payload), text=True, capture_output=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as error:
        status_path.write_text(json.dumps({"status": "FAILED", "checks": [], "error": type(error).__name__}))
        raise SystemExit("Medienprüfung konnte nicht rechtzeitig ausgeführt werden") from None
    if result.returncode:
        status_path.write_text(json.dumps({"status": "FAILED", "checks": [], "error": result.stderr[-8000:]}))
        print(result.stderr, file=sys.stderr)
        raise SystemExit("Medienprüfung konnte nicht vollständig ausgeführt werden")
    try:
        report = json.loads(result.stdout)
        if not valid_media_report(report, payload):
            raise ValueError("Unvollständiger Medienbericht")
    except (ValueError, TypeError):
        status_path.write_text(json.dumps({"status": "FAILED", "checks": [], "error": "Ungültiger Medienbericht"}))
        raise SystemExit("Medienprüfung lieferte keinen vollständigen Bericht") from None
    report["runtime"] = "HOST_NATIVE_TOOLS" if native else "EXISTING_LOCAL_FLASK_CONTAINER"
    report["duration_ms"] = round((time.monotonic() - started) * 1000)
    (directory / "coverage.json").write_text(json.dumps(report.pop("coverage")))
    status_path.write_text(json.dumps(report, ensure_ascii=True, indent=2))
    for check in report["checks"]:
        print(check["status"] + " " + check["id"], flush=True)
        for error in check["errors"]:
            print(error, flush=True)
    print(
        json.dumps(
            {
                "status": report["status"],
                "tests": len(report["checks"]),
                "classification": report["classification"],
                "runtime": report["runtime"],
                "tools": report["tools"],
            }
        )
    )
    raise SystemExit(0 if report["status"] == "PASSED" else 1)


if __name__ == "__main__":
    main()
