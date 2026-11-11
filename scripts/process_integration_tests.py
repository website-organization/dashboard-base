import hashlib
import importlib
import json
import sys
import unittest
from pathlib import Path

from coverage import Coverage


def main():
    directory = Path(".local/test-reports/process")
    directory.mkdir(parents=True, exist_ok=True)
    status = directory / "report.json"
    classification = "INTEGRATION_WITH_REAL_LOCAL_PROCESSES"
    status.write_text(json.dumps({"status": "RUNNING", "classification": classification, "checks": []}))
    coverage = Coverage(branch=True, source=["app"], omit=["app/test_cases/*"], config_file=False, data_file=str(directory / ".coverage"))
    coverage.start()
    from app.unit_result import DetailedResult

    catalog = [
        "integration.runner_processes",
        "integration.agent_processes",
        "integration.agent_protocol_processes",
        "integration.measurement_processes",
        "integration.website_probe_processes",
    ]
    selected = sys.argv[1:] or catalog
    if any(module not in catalog for module in selected):
        raise SystemExit("Unbekannter Prozessintegrationskatalog")
    checks = []
    for module in selected:
        suite = unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(module))
        for cases in suite:
            for case in cases:
                coverage.switch_context(case.id())
                result = DetailedResult()
                case.run(result)
                failures = result.failures + result.errors
                complete = result.testsRun == 1 and result.wasSuccessful() and not result.skipped and not result.expectedFailures
                record = {
                    "id": case.id(),
                    "status": "PASSED" if complete else "FAILED",
                    "cases": result.cases,
                    "errors": [failure[1] for failure in failures],
                }
                checks.append(record)
                print(record["status"] + " " + case.id(), flush=True)
                for failure in record["errors"]:
                    print(failure, flush=True)
    coverage.stop()
    coverage.save()
    coverage.json_report(outfile=str(directory / "coverage.json"), show_contexts=True)
    coverage.html_report(directory=str(directory / "coverage"), show_contexts=True)
    source_paths = [
        "app/runner_commands.py",
        "app/agent_cli.py",
        "app/agent_errors.py",
        "app/agent_images.py",
        "app/agent_workspace.py",
        "app/hosting_measurement.py",
        "app/source_process.py",
        "app/source_crawl.py",
        "app/site_health_process.py",
        "app/site_health_http.py",
        "app/site_health_result.py",
        "app/probe_protocol.py",
    ]
    report = {
        "status": "PASSED" if checks and all(check["status"] == "PASSED" for check in checks) else "FAILED",
        "classification": classification,
        "checks": checks,
        "actual_sources": {name: hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in source_paths},
        "external_boundary": "Own CLI/JSON children, invalid module requests and real process groups; no external HTTP/account/database/publication",
    }
    status.write_text(json.dumps(report, ensure_ascii=True, indent=2))
    print(json.dumps({"status": report["status"], "tests": len(checks), "classification": classification}))
    raise SystemExit(0 if report["status"] == "PASSED" else 1)


if __name__ == "__main__":
    main()
