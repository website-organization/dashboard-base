import hashlib
import importlib
import json
import sys
import unittest
from pathlib import Path

from coverage import Coverage

from integration.catalog import catalog


def main():
    directory = Path(".local/test-reports/integration")
    directory.mkdir(parents=True, exist_ok=True)
    coverage = Coverage(branch=True, source=["app"], omit=["app/test_cases/*"], config_file=False, data_file=str(directory / ".coverage"))
    source_hashes = {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in [*Path("app").rglob("*.py"), *Path("integration").rglob("*.py"), Path("scripts/integration_tests.py")]
    }
    coverage.start()
    from app.unit_result import DetailedResult

    modules = sys.argv[1:] or catalog
    checks = []
    for module in modules:
        if module not in catalog:
            raise SystemExit("Unbekannter Integrationskatalog")
        suite = unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(module))
        for cases in suite:
            for case in cases:
                coverage.switch_context(case.id())
                result = DetailedResult()
                case.run(result)
                failures = result.failures + result.errors
                status = "PASSED" if result.testsRun == 1 and result.wasSuccessful() and not (result.skipped or result.expectedFailures) else "FAILED"
                if not result.cases:
                    result.cases.append({"name": case.id(), "status": status, "kind": "EXAMPLE", "message": failures[0][1] if failures else None})
                record = {"id": case.id(), "status": status, "cases": result.cases, "errors": [failure[1] for failure in failures]}
                checks.append(record)
                print(status + " " + case.id(), flush=True)
                for failure in record["errors"]:
                    print(failure, flush=True)
    coverage.stop()
    coverage.save()
    coverage.json_report(outfile=str(directory / "coverage.json"), show_contexts=True)
    coverage.html_report(directory=str(directory / "coverage"), show_contexts=True)
    final_hashes = {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in [*Path("app").rglob("*.py"), *Path("integration").rglob("*.py"), Path("scripts/integration_tests.py")]
    }
    report = {
        "classification": "INTEGRATION_WITH_REAL_ISOLATED_POSTGRESQL",
        "checks": checks,
        "source_hashes": source_hashes,
        "sources_unchanged": source_hashes == final_hashes,
        "status": "PASSED" if checks and all(check["status"] == "PASSED" for check in checks) and source_hashes == final_hashes else "FAILED",
    }
    (directory / "report.json").write_text(json.dumps(report, ensure_ascii=True, indent=2))
    print(json.dumps({"status": report["status"], "tests": len(checks), "classification": report["classification"]}))
    raise SystemExit(0 if report["status"] == "PASSED" else 1)


if __name__ == "__main__":
    main()
