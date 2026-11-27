import hashlib
from pathlib import Path, PurePosixPath

from app.acceptance_report import acceptance_report, check_fingerprint, finish_check, prepare_check
from app.function_download_files import function_download_files
from app.implementation_check import check_implementation
from app.media_cache import cached_resource_bindings, media_assets
from app.media_references import check_media_references
from app.pipeline_round_actions import round_failures, run_round_action
from app.pipeline_source_checks import check_captured_source, check_rebuild_contract, require_phase_findings
from app.prepared_text_cache import verify_prepared_text_files
from app.runner_commands import RunnerCommandError
from app.source_preservation import check_source_preservation
from app.update_validation import check_updated_website
from app.website_form_transfer import transferred_source
from app.website_pipeline_unavailable import provider_failures
from app.website_validation import SiteValidationError

static_failures = (*provider_failures, *round_failures, RunnerCommandError)


def acceptance_tools(repository):
    names = ("package.json", "package-lock.json", "justfile", "pyproject.toml", "tsconfig.json")
    paths = [repository.root / name for name in names]
    paths.extend(path for folder in ("scripts", "shared") for path in (repository.root / folder).rglob("*") if path.is_file())
    records = {str(path.relative_to(repository.root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths if path.is_file()}
    program = Path(__file__).parent
    records["acceptance_program"] = hashlib.sha256(b"".join(path.read_bytes() for path in sorted(program.rglob("*.py")))).hexdigest()
    return records


def run_static_check(progress, workspace, repository, name, action):
    tools = acceptance_tools(repository)
    fingerprint = check_fingerprint(progress.state, workspace, name, tools)
    report, cached = prepare_check(progress.state, name, fingerprint)
    if cached:
        progress.save("ACCEPTANCE", acceptance=report)
        return report["checks"][name].get("result", {})
    if any(report["checks"][key]["status"] != "PASSED" for key in report["checks"][name]["dependencies"]):
        progress.save("ACCEPTANCE", acceptance=report)
        return None
    report["checks"][name]["status"] = "RUNNING"
    progress.save("ACCEPTANCE", acceptance=report)
    try:
        result = action()
    except SiteValidationError as error:
        report = finish_check(report, name, "FAILED", error.feedback, error.feedback)
        progress.save("ACCEPTANCE", acceptance=report)
        return None
    except static_failures as error:
        feedback = {"step": name, "issues": [{"path": "Website", "code": name + "-unavailable", "message": str(error)[:4000]}]}
        report = finish_check(report, name, "FAILED", feedback, feedback)
        report["checks"][name]["blocked_reason"] = type(error).__name__ + ": " + str(error)[:4000]
        progress.save("ACCEPTANCE", acceptance=report)
        return None
    report = acceptance_report(progress.state)
    report["checks"][name]["fingerprint"] = check_fingerprint(progress.state, workspace, name, tools)
    report = finish_check(report, name, "PASSED", {"fingerprint": report["checks"][name]["fingerprint"]})
    report["checks"][name]["result"] = result
    progress.save("ACCEPTANCE", acceptance=report)
    return result


def check_built_sources(progress, workspace, repository):
    def implementation_check():
        require_phase_findings(progress, 2)
        return check_implementation(progress, workspace)

    implementation = run_static_check(progress, workspace, repository, "implementation", implementation_check)
    media = run_static_check(progress, workspace, repository, "media", lambda: media_assets(progress, workspace))
    repository.receive(workspace)
    run_round_action(progress, 4, "repository_setup", repository.prepare)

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
        function_download_files(progress.state, workspace)
        return check_source_preservation(
            workspace,
            transferred_source(progress),
            [*cached_resource_bindings(progress), *progress.state.get("source_downloads", [])],
            progress.state.get("catalog_bindings", []),
            progress.state.get("map_bindings", []),
            review=progress.state,
        )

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
