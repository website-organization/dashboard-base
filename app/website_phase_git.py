from copy import deepcopy

from app.admin_change_identity import lead_directory
from app.build_artifact_layout import build_artifact_directory
from app.lead_git_repository import LeadGitRepository
from app.website_phase_git_recovery import begin_git_restore
from app.website_pipeline_phases import phase_order
from app.website_project_results import project_phase_number, project_phases


def phase_git_key(number, phase):
    if type(number) is not int or number < 1 or phase not in project_phases:
        raise ValueError("Phasencommit benötigt eine gültige Schleife und Phase")
    return f"{number}:{phase}"


def phase_git_repository(progress):
    return LeadGitRepository(lead_directory(build_artifact_directory(progress.build_id)))


def git_reference(progress, name):
    return f"refs/website-builds/{progress.build_id}/{name}"


def initialize_phase_git(progress):
    known = progress.state.get("lead_git", {})
    if known.get("policy") == 1:
        return
    initial = not any(
        record.get("started_at")
        for iteration in progress.state.get("pipeline", {}).get("rounds", [])
        for record in iteration.get("phases", {}).values()
    )
    with phase_git_repository(progress).locked() as repository:
        reference = git_reference(progress, "start")
        commit = repository.reference(reference)
        if commit is None:
            message = "Startcommit" if initial else "Vorhandener Arbeitsstand bei Aktivierung der Phasencommits"
            commit = repository.snapshot(f"{message} · Auftrag {progress.build_id}")
            repository.point(reference, commit)
    progress.save(progress.state["stage"], lead_git={"policy": 1, "start": commit, "initial": initial, "before": {}, "after": {}})


def before_phase_commit(progress, phase):
    number = progress.state["pipeline"]["round"]
    key = phase_git_key(number, phase)
    known = deepcopy(progress.state["lead_git"])
    if key in known["before"]:
        return
    if str(phase) in progress.state.get("phase_results", {}).get(str(number), {}):
        return
    record = progress.state["pipeline"]["rounds"][-1]["phases"][str(phase)]
    if record.get("started_at") and not (number == 1 and phase == phase_order(progress.state["pipeline"])[0] and known["initial"]):
        return
    generation = record.get("retry_generation", 0)
    with phase_git_repository(progress).locked() as repository:
        reference = git_reference(progress, f"before/{number}-{phase}-{generation}")
        commit = repository.reference(reference) or repository.command("rev-parse", "HEAD")
        repository.point(reference, commit)
    known["before"][key] = commit
    progress.save(progress.state["stage"], lead_git=known)


def after_phase_commit(progress, phase):
    pipeline = progress.state["pipeline"]
    number = pipeline["round"]
    key = phase_git_key(number, phase)
    known = deepcopy(progress.state["lead_git"])
    if key in known["after"] or pipeline["phase"] != phase:
        return
    record = pipeline["rounds"][-1]["phases"][str(phase)]
    if not record.get("finished_at"):
        return
    generation = record.get("retry_generation", 0)
    with phase_git_repository(progress).locked() as repository:
        reference = git_reference(progress, f"after/{number}-{phase}-{generation}")
        commit = repository.reference(reference)
        if commit is None:
            prefix = "" if pipeline.get("policy", 1) >= 5 else f"Schleife {number} · "
            position = project_phase_number(phase, pipeline.get("policy", 1))
            commit = repository.snapshot(f"{prefix}Phase {position} · {record['label']} · {record['status']}")
            repository.point(reference, commit)
    known["after"][key] = commit
    progress.save(progress.state["stage"], lead_git=known)


def restore_phase_commit(progress, request):
    from app.website_project_preview import stop_project_preview

    commit = request.get("git_commit")
    if not commit:
        return False
    key = phase_git_key(request["round"], request["phase"])
    if progress.state.get("lead_git", {}).get("before", {}).get(key) != commit:
        raise ValueError("Git-Rücksetzpunkt gehört nicht zum angeforderten Phasenversuch")
    stop_project_preview(progress.build_id)
    with phase_git_repository(progress).locked() as repository:
        begin_git_restore(progress, commit)
        repository.restore(commit)
    return True
