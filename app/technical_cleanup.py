from copy import deepcopy
from datetime import UTC, datetime

from flask import g

from app.job_deferred import JobDeferred
from app.pipeline_failure_types import round_failures
from app.technical_cleanup_checks import check_technical_candidate
from app.technical_cleanup_correction import correct_technical_candidate
from app.technical_cleanup_invalidation import invalidate_technical_cleanup
from app.technical_cleanup_release import cleanup_release_matches, technical_tooling
from app.technical_cleanup_state import CleanupRecorder
from app.website_pipeline_state import pipeline_phase
from app.website_snapshot import saved_response


def activate_cleanup_phase(progress):
    pipeline = deepcopy(progress.state["pipeline"])
    if not pipeline.get("technical_cleanup_policy"):
        pipeline["technical_cleanup_policy"] = 1
        pipeline["rounds"][-1]["phases"].setdefault(
            "7", {"label": "Technische Bereinigung", "status": "PENDING", "started_at": None, "finished_at": None, "reused": False, "actions": []}
        )
        previous = [
            entry
            for entry in progress.state.get("round_findings", [])
            if entry["phase"] == 4
            and entry["action"] in {"lint", "formatting", "lint_identity", "formatting_identity"}
            or entry["phase"] == 2
            and entry["action"] == "source_formatting"
        ]
        progress.save(
            progress.state["stage"],
            pipeline=pipeline,
            round_findings=[entry for entry in progress.state.get("round_findings", []) if entry not in previous],
            technical_cleanup_migration={"outer_round": pipeline["round"], "findings": previous},
        )


def ensure_technical_cleanup(progress, repository, workspace):
    activate_cleanup_phase(progress)
    recorder = CleanupRecorder(progress)
    previous_observer = g.get("technical_cleanup_observer")
    g.technical_cleanup_observer = recorder.observe
    try:
        released = progress.state.get("technical_cleanup", {}).get("release")
        if released and cleanup_release_matches(progress.state, workspace.fingerprint(), technical_tooling(repository)):
            return False
        invalidated = invalidate_technical_cleanup(progress.state, "Dateistand oder Prüfwerkzeuge nach technischer Freigabe verändert")
        if invalidated:
            progress.save("TECHNICAL_CLEANUP", **invalidated)
            recorder = CleanupRecorder(progress)
            g.technical_cleanup_observer = recorder.observe
        pipeline_phase(progress, 7)
        recorder.state.pop("release", None)
        recorder.state.pop("reason", None)
        recorder.begin("0:phase")
        while True:
            number = recorder.state["run"]
            key = str(number)
            check = recorder.state["nodes"].get(key + ":check", {})
            correction = recorder.state["nodes"].get(key + ":correct", {})
            run = recorder.state["nodes"].get(key + ":round", {})
            if not number or run.get("status") in {"COMPLETED", "PASSED"} or run.get("restart_required"):
                number += 1
                recorder.state["run"] = number
                key = str(number)
                recorder.begin(key + ":round")
                check = {}
            else:
                recorder.begin(key + ":round")
            if check.get("status") == "FAILED" and correction.get("started_at"):
                correct_technical_candidate(recorder, repository, workspace)
                continue
            passed = check_technical_candidate(recorder, repository, workspace)
            if passed is None:
                continue
            if not passed:
                correct_technical_candidate(recorder, repository, workspace)
                continue
            fingerprint, tooling = workspace.fingerprint(), technical_tooling(repository)
            run = recorder.state["nodes"][key + ":round"]
            if fingerprint != run["site_sha256"] or tooling != run["tooling_sha256"]:
                recorder.finish(key + ":check", "BLOCKED", "Dateistand oder Prüfwerkzeuge nach der Prüfung verändert.")
                recorder.finish(key + ":round", "BLOCKED", "Erneute vollständige Prüfung erforderlich.", restart_required=True)
                continue
            recorder.not_required(key + ":correct")
            repository.receive(workspace)
            recorder.state["release"] = {
                "outer_round": progress.state["pipeline"]["round"],
                "run": number,
                "site_sha256": fingerprint,
                "tooling_sha256": tooling,
                "checked_at": datetime.now(UTC).isoformat(),
            }
            recorder.finish(key + ":round", "PASSED", persist=False)
            recorder.finish("0:phase", "PASSED", checkpoint={"response": saved_response(workspace, progress.state.get("base_names", []))})
            return True
    except round_failures as error:
        if progress.state["pipeline"]["phase"] != 7:
            pipeline_phase(progress, 7)
        recorder.interrupt(error)
        raise JobDeferred("TECHNICAL_CLEANUP_PENDING", 30) from error
    finally:
        g.technical_cleanup_observer = previous_observer
