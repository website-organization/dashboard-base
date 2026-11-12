import importlib
import json
import sys
import unittest
from pathlib import Path

from coverage import Coverage


def main():
    directory = Path(".local/test-reports/integration")
    directory.mkdir(parents=True, exist_ok=True)
    coverage = Coverage(branch=True, source=["app"], omit=["app/test_cases/*"], config_file=False, data_file=str(directory / ".coverage"))
    coverage.start()
    from app.unit_result import DetailedResult

    catalog = [
        "integration.access",
        "integration.payment_import",
        "integration.payment_reconciliation",
        "integration.portal_updates",
        "integration.queue_lifecycle",
        "integration.queue_concurrency",
        "integration.queue_history",
        "integration.hosting_reservations",
        "integration.hosting_concurrency",
        "integration.portal_upload_errors",
        "integration.preview_acceptance",
        "integration.preview_security",
        "integration.preview_concurrency",
        "integration.retirement_requests",
        "integration.retirement_source",
        "integration.domain_authorization",
        "integration.domain_transitions",
        "integration.domain_git",
        "integration.domain_receipts",
        "integration.customer_orders",
        "integration.invoice_snapshots",
        "integration.settings_snapshots",
        "integration.mail_delivery",
        "integration.mail_drafts",
        "integration.mail_recovery",
        "integration.mail_invoice_context",
        "integration.mail_inbox",
        "integration.mail_sync",
        "integration.build_git",
        "integration.build_conflicts",
        "integration.build_progress",
        "integration.build_repository",
        "integration.build_failures",
        "integration.hosting_retirement",
        "integration.hosting_retirement_proofs",
        "integration.hosting_collector",
        "integration.lead_decisions",
        "integration.lead_undo",
        "integration.lead_build_jobs",
        "integration.hosting_warning",
        "integration.hosting_schedule",
        "integration.target_import",
        "integration.authentication",
        "integration.system_mail_delivery",
        "integration.system_mail_revalidation",
        "integration.demo_sessions",
        "integration.preview_password",
        "integration.reviewer_access",
        "integration.preview_handoff",
        "integration.reviewer_races",
        "integration.media_cache",
        "integration.media_cache_limits",
        "integration.media_cache_transitions",
        "integration.bank_sync",
        "integration.bank_schedule",
        "integration.customer_inventory",
        "integration.customer_stage",
        "integration.customer_documents",
        "integration.website_inventory",
        "integration.hosting_settings",
        "integration.website_health",
        "integration.worker",
        "integration.worker_renewal",
        "integration.health_schedule",
        "integration.domain_probe_authorization",
        "integration.domain_public_access",
        "integration.domain_probe_health",
        "integration.customer_domain_configuration",
        "integration.customer_domain_checks",
        "integration.domain_dns_refresh",
    ]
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
                complete = result.testsRun == 1 and result.wasSuccessful() and not result.skipped and not result.expectedFailures
                status = "PASSED" if complete else "FAILED"
                record = {"id": case.id(), "status": status, "cases": result.cases, "errors": [failure[1] for failure in failures]}
                checks.append(record)
                print(status + " " + case.id(), flush=True)
                for failure in record["errors"]:
                    print(failure, flush=True)
    coverage.stop()
    coverage.save()
    coverage.json_report(outfile=str(directory / "coverage.json"), show_contexts=True)
    coverage.html_report(directory=str(directory / "coverage"), show_contexts=True)
    report = {
        "classification": "INTEGRATION_WITH_REAL_ISOLATED_POSTGRESQL",
        "checks": checks,
        "status": "PASSED" if checks and all(check["status"] == "PASSED" for check in checks) else "FAILED",
    }
    (directory / "report.json").write_text(json.dumps(report, ensure_ascii=True, indent=2))
    print(json.dumps({"status": report["status"], "tests": len(checks), "classification": report["classification"]}))
    raise SystemExit(0 if report["status"] == "PASSED" else 1)


if __name__ == "__main__":
    main()
