import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

from coverage import Coverage

from scripts.frontend_coverage import collect_frontend_coverage


def main():
    node_version = subprocess.check_output(["node", "--version"], text=True).strip()
    if node_version != "v" + Path(".nvmrc").read_text().strip():
        raise SystemExit("Für reproduzierbare Frontend-Prüfungen die Projektversion aus .nvmrc wählen: nvm use")
    parser = argparse.ArgumentParser()
    parser.add_argument("identifiers", nargs="*")
    arguments = parser.parse_args()
    directory = Path(".local/test-reports/unit")
    directory.mkdir(parents=True, exist_ok=True)
    for name in ["native", "v8"]:
        frontend_coverage = Path(".local/test-reports/frontend") / name
        shutil.rmtree(frontend_coverage, ignore_errors=True)
        frontend_coverage.mkdir(parents=True, exist_ok=True)
    os.environ["DASHBOARD_FRONTEND_COVERAGE"] = "1"
    coverage = Coverage(
        branch=True,
        source=["app", ".test-assets/controller", ".test-assets/websites/scripts"],
        omit=["app/test_cases/*"],
        config_file=False,
        data_file=str(directory / ".coverage"),
    )
    coverage.start()
    source_hashes = {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in [*Path("app").rglob("*.py"), *Path("integration").rglob("*.py"), Path("scripts/unit_tests.py")]
    }
    from app.admin_test_catalog import unit_catalog, unit_tests
    from app.controller_test_source import controller_source
    from app.unit_result import execute_unit
    from app.website_test_source import website_source

    identifiers = arguments.identifiers or list(unit_tests)
    unknown = set(identifiers) - unit_tests.keys()
    if unknown:
        raise SystemExit("Unbekannte Tests: " + ", ".join(sorted(unknown)))
    checks = []
    for identifier in identifiers:
        coverage.switch_context(identifier)
        check = execute_unit(identifier, unit_tests[identifier])
        checks.append(check)
        print(f"{check['status']} {identifier} ({len(check['cases'])} Fälle)", flush=True)
        if check["message"]:
            print(check["message"], flush=True)
    coverage.stop()
    coverage.save()
    coverage.json_report(outfile=str(directory / "coverage.json"), show_contexts=True)
    coverage.html_report(directory=str(directory / "coverage"), show_contexts=True)
    _, source = controller_source()
    _, websites = website_source()
    final_hashes = {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in [*Path("app").rglob("*.py"), *Path("integration").rglob("*.py"), Path("scripts/unit_tests.py")]
    }
    report = {
        "status": "PASSED" if all(check["status"] == "PASSED" for check in checks) and source_hashes == final_hashes else "FAILED",
        "source_hashes": source_hashes,
        "sources_unchanged": source_hashes == final_hashes,
        "catalog": unit_catalog(),
        "checks": checks,
        "controller_source": source,
        "website_source": websites,
        "node_version": node_version,
        "frontend_coverage": ".local/test-reports/frontend/coverage",
    }
    (directory / "report.json").write_text(json.dumps(report, ensure_ascii=True, indent=2))
    print(json.dumps({"status": report["status"], "tests": len(checks), "cases": sum(len(check["cases"]) for check in checks)}))
    collect_frontend_coverage(checks)
    raise SystemExit(0 if report["status"] == "PASSED" else 1)


if __name__ == "__main__":
    main()
