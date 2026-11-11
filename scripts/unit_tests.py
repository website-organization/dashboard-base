import argparse
import json
from pathlib import Path

from coverage import Coverage


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("identifiers", nargs="*")
    arguments = parser.parse_args()
    directory = Path(".local/test-reports/unit")
    directory.mkdir(parents=True, exist_ok=True)
    coverage = Coverage(
        branch=True,
        source=["app", ".test-assets/controller"],
        omit=["app/test_cases/*"],
        config_file=False,
        data_file=str(directory / ".coverage"),
    )
    coverage.start()
    from app.admin_test_catalog import unit_catalog, unit_tests
    from app.controller_test_source import controller_source
    from app.unit_result import execute_unit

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
    report = {
        "status": "PASSED" if all(check["status"] == "PASSED" for check in checks) else "FAILED",
        "catalog": unit_catalog(),
        "checks": checks,
        "controller_source": source,
    }
    (directory / "report.json").write_text(json.dumps(report, ensure_ascii=True, indent=2))
    print(json.dumps({"status": report["status"], "tests": len(checks), "cases": sum(len(check["cases"]) for check in checks)}))
    raise SystemExit(0 if report["status"] == "PASSED" else 1)


if __name__ == "__main__":
    main()
