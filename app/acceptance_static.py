from pathlib import PurePosixPath

from app.acceptance_report import acceptance_report, check_fingerprint, finish_check, prepare_check
from app.acceptance_tools import acceptance_tools
from app.function_download_files import function_download_files
from app.implementation_check import check_implementation
from app.media_cache import cached_resource_bindings
from app.media_inventory_check import inspect_media_assets
from app.media_references import check_media_references
from app.pipeline_check_collection import collect_check, require_no_findings
from app.pipeline_round_actions import record_round_finding, round_failures
from app.pipeline_source_checks import check_captured_source, check_rebuild_contract
from app.prepared_text_cache import verify_prepared_text_files
from app.runner_commands import RunnerCommandError
from app.source_preservation import check_source_preservation
from app.update_validation import check_updated_website
from app.website_form_transfer import transferred_source
from app.website_pipeline_unavailable import provider_failures

static_failures = (*provider_failures, *round_failures, RunnerCommandError)


def run_static_check(progress, workspace, repository, name, action):
    report = acceptance_report(progress.state)
    fingerprint = None
    try:
        tools = acceptance_tools(repository)
        fingerprint = check_fingerprint(progress.state, workspace, name, tools)
        report, cached = prepare_check(progress.state, name, fingerprint)
        if cached:
            progress.save("ACCEPTANCE", acceptance=report)
            return report["checks"][name].get("result", {})
    except static_failures as error:
        record_round_finding(progress, 4, name + "_identity", error)
    report["checks"][name]["status"] = "RUNNING"
    progress.save("ACCEPTANCE", acceptance=report)
    result, issues = None, []
    try:
        before = workspace.fingerprint()
        result = action()
        if workspace.fingerprint() != before:
            raise ValueError("Prüfung hat den eingefrorenen Website-Stand verändert")
    except static_failures as error:
        feedback = record_round_finding(progress, 4, name, error)
        issues.extend(feedback.get("issues", []))
    phase = {"capture": 0, "planning": 1, "implementation": 2, "test_plan": 3}.get(name)
    issues.extend(
        issue for entry in progress.state.get("round_findings", []) if entry["phase"] == phase for issue in entry["feedback"].get("issues", [])
    )
    status = "FAILED" if issues else "PASSED"
    report = finish_check(
        acceptance_report(progress.state), name, status, {"fingerprint": fingerprint}, {"step": name, "issues": issues} if issues else None
    )
    report["checks"][name].update(fingerprint=fingerprint, result=result)
    progress.save("ACCEPTANCE", acceptance=report)
    return result if status == "PASSED" else None


def check_built_sources(progress, workspace, repository):
    def implementation_check():
        return check_implementation(progress, workspace)

    implementation = run_static_check(progress, workspace, repository, "implementation", implementation_check)
    media = run_static_check(progress, workspace, repository, "media", lambda: inspect_media_assets(progress, workspace))

    def formatting():
        names = [
            f"all_websites/{repository.slug}/{name}"
            for name in workspace.inventory()
            if PurePosixPath(name).suffix in {".html", ".css", ".ts", ".tsx", ".json"}
        ]
        repository.check_command("format", ["node_modules/.bin/prettier", "--check", *names])
        verify_prepared_text_files(progress.state, workspace)
        return {"formatting": "PASSED"}

    def content():
        if progress.brief.get("update_request_id"):
            return check_updated_website(workspace, progress.state["source"])
        issues = []
        collect_check("download_information", "Website", lambda: function_download_files(progress.state, workspace), issues)
        result = collect_check(
            "source_preservation",
            "Website",
            lambda: check_source_preservation(
                workspace,
                transferred_source(progress),
                [*cached_resource_bindings(progress), *progress.state.get("source_downloads", [])],
                progress.state.get("catalog_bindings", []),
                progress.state.get("map_bindings", []),
                review=progress.state,
            ),
            issues,
        )
        require_no_findings("content", issues)
        return result

    actions = {
        "capture": lambda: check_captured_source(progress),
        "planning": lambda: check_rebuild_contract(progress),
        "static_media_references": lambda: check_media_references(workspace),
        "content": content,
        "lint": repository.check_lint,
    }
    formatted = run_static_check(progress, workspace, repository, "formatting", formatting)
    results = {"implementation": implementation, "media": media, "formatting": formatted}
    results.update({name: run_static_check(progress, workspace, repository, name, action) for name, action in actions.items()})
    checks = {key: value for result in results.values() if result is not None for key, value in result.items()}
    if results["content"] is None:
        checks.update(dict.fromkeys(("original_text", "original_links", "original_forms", "viewport"), "FAILED"))
    return checks
