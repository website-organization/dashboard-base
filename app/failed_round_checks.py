from pathlib import Path

from app.acceptance_report import acceptance_report, finish_check
from app.media_cache import cached_resource_bindings
from app.media_references import check_media_references
from app.runner_commands import RunnerCommandError
from app.source_preservation import check_source_preservation
from app.website_form_transfer import transferred_source
from app.website_validation import SiteValidationError


def record_failed_round_check(progress, name, execute=None, reason=None):
    report = acceptance_report(progress.state)
    if reason:
        evidence = {"execution": "NOT_EXECUTED", "reason": reason}
        report = finish_check(report, name, "BLOCKED", evidence)
        report["checks"][name]["blocked_reason"] = reason
    else:
        report["checks"][name]["status"] = "RUNNING"
        progress.save("ACCEPTANCE", acceptance=report)
        try:
            evidence = execute() or {}
            report = finish_check(acceptance_report(progress.state), name, "PASSED", evidence)
        except SiteValidationError as error:
            report = finish_check(acceptance_report(progress.state), name, "FAILED", error.feedback, error.feedback)
        except (RunnerCommandError, ValueError, KeyError, TypeError, OSError) as error:
            feedback = {"step": name, "issues": [{"path": "Website", "code": name + "-failed", "message": str(error)[:4000]}]}
            report = finish_check(acceptance_report(progress.state), name, "FAILED", feedback, feedback)
    progress.save("ACCEPTANCE", acceptance=report)


def check_failed_round(progress, workspace, repository):
    inventory = workspace.inventory()
    texts = [name for name in inventory if Path(name).suffix in {".html", ".css", ".ts", ".tsx", ".json"}]
    unavailable = None
    try:
        repository.receive(workspace)
        repository.prepare()
    except (RunnerCommandError, ValueError, OSError) as error:
        unavailable = str(error)[:4000]

    def media():
        assets = cached_resource_bindings(progress)
        paths = {entry["path"]: entry["sha256"] for entry in assets}
        snapshot = workspace.snapshot()
        issues = [{"path": e["path"], "code": "media-bytes-changed"} for e in snapshot if e["path"] in paths and e["sha256"] != paths[e["path"]]]
        if issues:
            raise SiteValidationError({"step": "media", "issues": issues})
        return {"files": len(paths), "execution": "COMPLETED"}

    def formatting():
        names = [f"all_websites/{repository.slug}/{name}" for name in texts]
        return repository.check_command("format", ["node_modules/.bin/prettier", "--check", *names])

    def content():
        return check_source_preservation(
            workspace,
            transferred_source(progress),
            [*cached_resource_bindings(progress), *progress.state.get("source_downloads", [])],
            progress.state.get("catalog_bindings", []),
            progress.state.get("map_bindings", []),
            review=progress.state,
        )

    record_failed_round_check(progress, "media", media)
    record_failed_round_check(progress, "formatting", formatting, unavailable or (None if texts else "Keine übernommenen Textdateien vorhanden"))
    record_failed_round_check(progress, "static_media_references", lambda: check_media_references(workspace))
    record_failed_round_check(progress, "content", content)
    record_failed_round_check(
        progress, "lint", repository.check_lint, unavailable or (None if texts else "Keine übernommenen Quelldateien vorhanden")
    )
    index = workspace.site / "index.html"
    if not unavailable and index.is_file() and index.stat().st_size:
        record_failed_round_check(progress, "selective_build", lambda: repository.check_command("build", ["just", "build-site", repository.slug]))
        report = acceptance_report(progress.state)
        if report["checks"]["selective_build"]["status"] == "PASSED":
            evidence = {"execution": "COMPLETED", "local_build": "PASSED", "reason": "Kein freigegebenes versioniertes Artefakt dieser Umsetzung"}
            report = finish_check(report, "selective_build", "BLOCKED", evidence)
            progress.save("ACCEPTANCE", acceptance=report)
    else:
        record_failed_round_check(progress, "selective_build", reason=unavailable or "Einstiegsseite fehlt; kein ausführbarer Website-Build möglich")
    report = acceptance_report(progress.state)
    evidence = {"execution": "COMPLETED", "plan_created": True, "execution_ready": False, "reason": "Prüfplan enthält blockierte Browserfälle"}
    progress.save("ACCEPTANCE", acceptance=finish_check(report, "test_plan", "BLOCKED", evidence))
    for name in ("publication", "reachability", "preview_protection", "browser", "media_quality"):
        record_failed_round_check(
            progress, name, reason="Der Entwurf wurde nicht vollständig übernommen; kein zugehöriges geschütztes Prüfarbeitsartefakt"
        )
