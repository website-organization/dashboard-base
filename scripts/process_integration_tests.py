import hashlib
import importlib
import json
import shutil
import sys
import unittest
from pathlib import Path

from coverage import Coverage

from scripts.website_process_coverage import collect_website_process_coverage


def main():
    from app.controller_test_source import controller_source

    controller_directory, controller_manifest = controller_source()
    directory = Path(".local/test-reports/process")
    directory.mkdir(parents=True, exist_ok=True)
    children = directory / "website-children"
    shutil.rmtree(children, ignore_errors=True)
    children.mkdir()
    javascript = directory / "website-v8"
    shutil.rmtree(javascript, ignore_errors=True)
    javascript.mkdir()
    status = directory / "report.json"
    classification = "INTEGRATION_WITH_REAL_LOCAL_PROCESSES"
    status.write_text(json.dumps({"status": "RUNNING", "classification": classification, "checks": []}))
    coverage = Coverage(
        branch=True,
        source=["app", str(controller_directory)],
        omit=["app/test_cases/*"],
        config_file=False,
        data_file=str(directory / ".coverage"),
    )
    coverage.start()
    from app.unit_result import DetailedResult
    from app.website_test_source import website_source

    website_directory, website_manifest = website_source()
    source_paths_before = [
        *Path("app").rglob("*.py"),
        *Path("integration").rglob("*.py"),
        Path("scripts/process_integration_tests.py"),
        Path("scripts/website_process_coverage.py"),
        Path("package.json"),
        Path(".nvmrc"),
    ]
    source_paths_before += [(website_directory / name).relative_to(Path.cwd()) for name in website_manifest["files"]]
    source_paths_before += [(controller_directory / name).relative_to(Path.cwd()) for name in [*controller_manifest["files"], "manifest.json"]]
    source_hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in source_paths_before}

    catalog = [
        "integration.controller_transfer_processes",
        "integration.controller_archive_processes",
        "integration.controller_metrics_processes",
        "integration.controller_metric_writes",
        "integration.controller_git_processes",
        "integration.controller_credentials",
        "integration.controller_mock_retirement",
        "integration.runner_processes",
        "integration.agent_processes",
        "integration.agent_protocol_processes",
        "integration.generation_document_input",
        "integration.image_inspection_processes",
        "integration.measurement_processes",
        "integration.website_probe_processes",
        "integration.website_publish_processes",
        "integration.website_storage_processes",
        "integration.website_purge_processes",
        "integration.website_selection_processes",
        "integration.website_sequence_processes",
        "integration.website_build_processes",
        "integration.website_guard_processes",
        "integration.website_credentials_processes",
        "integration.website_credential_inputs",
        "integration.website_remote_release_processes",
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
                if not result.cases:
                    result.cases.append({"name": case.id(), "status": "PASSED" if complete else "FAILED", "kind": "EXAMPLE"})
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
    coverage.combine([str(children)], strict=False, keep=True)
    coverage.save()
    coverage.json_report(outfile=str(directory / "coverage.json"), show_contexts=True)
    coverage.html_report(directory=str(directory / "coverage"), show_contexts=True)
    javascript_coverage = collect_website_process_coverage(checks, directory)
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
    final_hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in source_paths_before}
    report = {
        "status": "PASSED" if checks and all(check["status"] == "PASSED" for check in checks) and source_hashes == final_hashes else "FAILED",
        "classification": classification,
        "checks": checks,
        "source_hashes": source_hashes,
        "sources_unchanged": source_hashes == final_hashes,
        "website_source": website_manifest,
        "controller_source": controller_manifest,
        "website_javascript_coverage": javascript_coverage,
        "actual_sources": {name: hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in source_paths},
        "external_boundary": "Local CLI/HTTP/files; remote SFTP replaced by own copy child; no external account, database or publication",
    }
    status.write_text(json.dumps(report, ensure_ascii=True, indent=2))
    print(json.dumps({"status": report["status"], "tests": len(checks), "classification": classification}))
    raise SystemExit(0 if report["status"] == "PASSED" else 1)


if __name__ == "__main__":
    main()
