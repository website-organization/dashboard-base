from flask import current_app, g

from app.agent_cli import generate_changes
from app.job_deferred import JobDeferred
from app.pipeline_failure_types import round_failures
from app.technical_cleanup_checks import check_technical_candidate
from app.technical_cleanup_correction import correct_technical_candidate
from app.technical_cleanup_state import CleanupRecorder
from app.website_iteration_context import iteration_phase_context
from app.website_project_results import public_result


def project_technical_changes(progress, workspace, feedback):
    configuration = current_app.config
    brief = {
        "independent_website": True,
        "context": iteration_phase_context(progress, 7),
        "technical_findings": feedback,
        "task": "Behebe ausschließlich die Werkzeugbefunde. Erhalte Seitenpläne, Inhalte, Medien und Funktionen. "
        "Ändere keine Konfigurationen, Prüfregeln oder Werkzeugversionen. Die nächste Werkzeugprüfung entscheidet über den Erfolg.",
    }
    return generate_changes(
        workspace,
        brief,
        binary=configuration["CODEX_BINARY"],
        authentication_directory=configuration.get("CODEX_HOME"),
        timeout=configuration["CODEX_TIMEOUT"],
    )


def clean_website_project(progress, repository, workspace):
    saved = progress.state.get("technical_cleanup", {})
    if saved.get("outer_round") == progress.state["pipeline"]["round"] and saved.get("nodes", {}).get("0:phase", {}).get("status") == "PASSED":
        return {"technical_cleanup": public_result(saved)}
    recorder = CleanupRecorder(progress)
    previous_observer = g.get("technical_cleanup_observer")
    g.technical_cleanup_observer = recorder.observe
    try:
        recorder.state.pop("reason", None)
        recorder.state.pop("release", None)
        recorder.begin("0:phase")
        while True:
            number = recorder.state["run"]
            key = str(number)
            run = recorder.state["nodes"].get(key + ":round", {})
            if not number or run.get("status") in {"PASSED", "COMPLETED", "BLOCKED"}:
                number += 1
                recorder.state["run"] = number
                key = str(number)
            recorder.begin(key + ":round")
            check = recorder.state["nodes"].get(key + ":check", {})
            correction = recorder.state["nodes"].get(key + ":correct", {})
            if check.get("status") == "FAILED" and correction.get("started_at"):
                correct_technical_candidate(recorder, repository, workspace)
                continue
            passed = check_technical_candidate(recorder, repository, workspace)
            if passed is None:
                continue
            if not passed:
                correct_technical_candidate(recorder, repository, workspace)
                continue
            recorder.not_required(key + ":correct")
            recorder.finish(key + ":round", "PASSED", persist=False)
            recorder.finish("0:phase", "PASSED")
            return {"technical_cleanup": public_result(recorder.state)}
    except round_failures as error:
        recorder.interrupt(error)
        raise JobDeferred("TECHNICAL_CLEANUP_PENDING", 30) from error
    finally:
        g.technical_cleanup_observer = previous_observer
