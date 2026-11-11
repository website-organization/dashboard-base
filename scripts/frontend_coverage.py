import json
import subprocess
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname


def prepare_frontend_coverage(checks):
    native = Path(".local/test-reports/frontend/native")
    destination = Path(".local/test-reports/frontend/v8")
    destination.mkdir(parents=True, exist_ok=True)
    paths = list(native.glob("*.json"))
    if any(check["id"].startswith("frontend-") for check in checks) and not paths:
        raise RuntimeError("Native V8-Ergebnisse der ausgeführten Frontend-Prüfungen fehlen")
    for path in paths:
        value = json.loads(path.read_text())
        for entry in value.get("source-map-cache", {}).values():
            mapping = entry.get("data")
            if mapping:
                mapping["sources"] = [
                    url2pathname(urlsplit(source).path) if source.startswith("file://") else source for source in mapping["sources"]
                ]
        (destination / path.name).write_text(json.dumps(value))


def validate_frontend_coverage(checks):
    directory = Path(".local/test-reports/frontend/coverage")
    report = json.loads((directory / "coverage-final.json").read_text())
    controls = {
        "frontend-calendar-ranges": ("frontends/shared/statistics-period.ts", "statisticsRange", "statisticsPeriod"),
        "frontend-job-times": ("frontends/admin/job-format.ts", "jobDuration", "jobBadge"),
        "frontend-upload-boundaries": ("frontends/customer/uploads.ts", "validateFiles", "renderFiles"),
    }
    for check in checks:
        if check["status"] != "PASSED" or check["id"] not in controls:
            continue
        path, executed, untouched = controls[check["id"]]
        value = report.get(str(Path(path).resolve()))
        if value is None:
            raise RuntimeError("Frontend-Quelldatei fehlt im Abdeckungsbericht: " + path)
        hits = {item["name"]: value["f"][identifier] for identifier, item in value["fnMap"].items()}
        if hits.get(executed, 0) <= 0 or hits.get(untouched) != 0:
            raise RuntimeError("Frontend-Abdeckung unterscheidet getestete und unaufgerufene Funktionen nicht: " + path)
    return {
        "status": "PASSED",
        "files": len(report),
        "summary": json.loads((directory / "coverage-summary.json").read_text())["total"],
        "limitations": [
            "Unloaded TypeScript files have synthetic zero-coverage entries; their actual function/branch count requires the separate inventory.",
            "Combined frontend scenarios do not provide per-scenario coverage contexts; the explicit behavior plan maps scenarios to sources.",
        ],
    }


def collect_frontend_coverage(checks):
    prepare_frontend_coverage(checks)
    subprocess.run(["node_modules/.bin/c8", "report"], check=True)
    summary = validate_frontend_coverage(checks)
    Path(".local/test-reports/frontend/verification.json").write_text(json.dumps(summary, indent=2))
    return summary
