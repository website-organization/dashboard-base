from pathlib import PurePosixPath

from app.acceptance_report import acceptance_report, check_fingerprint, finish_check, prepare_check
from app.acceptance_runtime_inputs import static_runtime_inputs
from app.acceptance_tools import acceptance_tools
from app.agent_files import check_website_text_style
from app.agent_workspace import agent_workspace
from app.function_download_files import function_download_files
from app.implementation_check import check_implementation
from app.media_cache import cached_resource_bindings
from app.media_inventory_check import inspect_media_assets
from app.media_references import check_media_references
from app.pipeline_check_collection import collect_check, require_no_findings
from app.pipeline_round_actions import record_round_action, record_round_finding, round_failures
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
    identity_issues = []
    try:
        tools = acceptance_tools(repository, name)
        fingerprint_review = {**progress.state, **static_runtime_inputs(progress.state, name)}
        if name in {"media", "content"}:
            fingerprint_review = {**fingerprint_review, "cached_resources": cached_resource_bindings(progress)}
        fingerprint = check_fingerprint(fingerprint_review, workspace, name, tools)
        report, cached = prepare_check(progress.state, name, fingerprint)
        if cached:
            progress.save("ACCEPTANCE", acceptance=report)
            record_round_action(progress, 4, name, "REUSED", reused=True)
            return report["checks"][name].get("result", {})
    except static_failures as error:
        identity_issues = record_round_finding(progress, 4, name + "_identity", error).get("issues", [])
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
    issues.extend(identity_issues)
    if not issues:
        findings = [
            {**entry, "resolved_by": name} if entry["phase"] == 4 and entry["action"] in {name, name + "_identity"} else entry
            for entry in progress.state.get("round_findings", [])
        ]
        progress.save("ACCEPTANCE", round_findings=findings)
    status = "FAILED" if issues else "PASSED"
    report = finish_check(
        acceptance_report(progress.state), name, status, {"fingerprint": fingerprint}, {"step": name, "issues": issues} if issues else None
    )
    report["checks"][name].update(fingerprint=fingerprint, result=result)
    progress.save("ACCEPTANCE", acceptance=report)
    record_round_action(progress, 4, name, status)
    return result if status == "PASSED" else None


def check_built_sources(progress, workspace, repository):
    def implementation_check():
        return check_implementation(progress, workspace)

    implementation = run_static_check(progress, workspace, repository, "implementation", implementation_check)
    media = run_static_check(progress, workspace, repository, "media", lambda: inspect_media_assets(progress, workspace))

    def repository_check(action):
        with agent_workspace(repository.slug, repository.site) as copied:
            if copied.fingerprint() != workspace.fingerprint():
                raise ValueError("Repository und eingefrorener Prüfkandidat unterscheiden sich; dieser Repository-Prüfpunkt ist nicht ausführbar")
        return action()

    def formatting():
        issues = []
        for entry in workspace.snapshot():
            if "content" in entry:
                collect_check(
                    "file_style",
                    entry["path"],
                    lambda entry=entry: check_website_text_style(entry["content"], entry["path"]),
                    issues,
                )
        names = [
            f"all_websites/{repository.slug}/{name}"
            for name in workspace.inventory()
            if PurePosixPath(name).suffix in {".html", ".css", ".ts", ".tsx", ".json"}
        ]
        collect_check(
            "prettier",
            "Website",
            lambda: repository_check(lambda: repository.check_command("format", ["node_modules/.bin/prettier", "--check", *names])),
            issues,
        )
        collect_check("prepared_files", "Website", lambda: verify_prepared_text_files(progress.state, workspace), issues)
        require_no_findings("formatting", issues)
        return {"formatting": "PASSED"}

    def content():
        if progress.brief.get("update_request_id"):
            return check_updated_website(workspace, progress.state.get("update_source", progress.state["source"]), progress.state.get("update_plan"))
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
        "lint": lambda: repository_check(repository.check_lint),
    }
    formatted = run_static_check(progress, workspace, repository, "formatting", formatting)
    results = {"implementation": implementation, "media": media, "formatting": formatted}
    results.update({name: run_static_check(progress, workspace, repository, name, action) for name, action in actions.items()})
    checks = {key: value for result in results.values() if result is not None for key, value in result.items()}
    if results["content"] is None:
        checks.update(dict.fromkeys(("original_text", "original_links", "original_forms", "viewport"), "FAILED"))
    return checks
