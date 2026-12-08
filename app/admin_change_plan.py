import json
from copy import deepcopy

from app.admin_change_media_plan import validate_change_media
from app.admin_change_paths import change_check_kind, change_route_path, validate_technical_target
from app.admin_change_schema import change_plan_schema
from app.agent_files import website_path
from app.build_artifact_files import write_artifact_file
from app.website_planning_validation import validate_schema
from app.website_project_agents import project_agent_instructions
from app.website_project_files import project_configuration
from app.website_project_results import project_phase_directory


def validate_change_plan(plan, enhanced=False, workspace=None):
    plan = deepcopy(plan)
    if isinstance(plan, dict) and isinstance(plan.get("checks"), list):
        for entry in plan["checks"]:
            if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
                continue
            entry["kind"] = change_check_kind(entry)
            if entry["kind"] == "BROWSER":
                try:
                    entry["path"] = change_route_path(entry["path"])
                except ValueError as error:
                    raise ValueError(f"Prüfung {entry.get('id', '?')}: ungültiger Seitenpfad {entry['path'][:180]!r}: {error}") from error
    if enhanced and isinstance(plan, dict) and isinstance(plan.get("media_goals"), list):
        for task in plan["media_goals"]:
            if isinstance(task, dict):
                task.setdefault("references", [])
    validate_schema(plan, change_plan_schema(enhanced))
    if enhanced:
        validate_change_media(plan, workspace)
    goals = {entry["id"]: entry for entry in plan["goals"]}
    if len(goals) != len(plan["goals"]):
        raise ValueError("Änderungsplan enthält doppelte Goals")
    complete = set()
    while len(complete) < len(goals):
        ready = {key for key, entry in goals.items() if set(entry["depends_on"]) <= complete}
        if not ready - complete:
            raise ValueError("Goal-Abhängigkeiten fehlen oder bilden einen Zyklus")
        complete.update(ready)
    for goal in goals.values():
        for name in goal["files"]:
            try:
                website_path(name, media=True)
            except ValueError as error:
                raise ValueError(f"Goal {goal['id']}: ungültiger Dateipfad {name[:180]!r}: {error}") from error
            if name in project_configuration or name.startswith("scripts/"):
                raise ValueError("Änderungsplan darf keine Prüfwerkzeuge oder Konfigurationen verändern")
    checks = plan["checks"]
    if len({entry["id"] for entry in checks}) != len(checks):
        raise ValueError("Prüfplan enthält doppelte Elementkennungen")
    for entry in checks:
        if entry["id"].startswith("technical-"):
            raise ValueError("Prüfkennungen dürfen nicht den reservierten Präfix technical- verwenden")
        if not set(entry["task_ids"]) <= set(goals):
            raise ValueError(f"Prüfung {entry['id']}: zugeordnete Goals fehlen")
        if entry["kind"] == "TECHNICAL":
            try:
                validate_technical_target(entry["path"])
            except ValueError as error:
                raise ValueError(f"Prüfung {entry['id']}: ungültiger technischer Bereich {entry['path'][:180]!r}: {error}") from error
    if {key for entry in checks for key in entry["task_ids"]} != set(goals):
        raise ValueError("Jedes Änderungs-Goal benötigt konkrete Abnahmekriterien zur Prüfung")
    return plan


def plan_admin_change(progress, workspace, assess):
    policy = progress.state["pipeline"]["policy"]
    enhanced = policy == 8
    design = progress.state.get("admin_change", {}).get("design")
    if enhanced and not design:
        raise ValueError("Planung benötigt die verbindlichen Designvorgaben")
    prompt = {
        "instructions": project_agent_instructions(workspace, 0),
        "admin_instruction": progress.brief["requested_changes"],
        "website_code": [{"path": name, "content": content.decode()} for name, content in workspace.files(text_only=True).items()],
    }
    if enhanced:
        prompt.update(design=design, media_inventory=[{"path": path, "bytes": size} for path, size in workspace.inventory().items()])
    before = workspace.fingerprint()
    plan = validate_change_plan(assess(progress, workspace, 0, prompt, change_plan_schema(enhanced)), enhanced, workspace)
    if before != workspace.fingerprint():
        raise ValueError("Die reine Textplanung hat Website-Code verändert")
    directory = project_phase_directory(workspace.directory, 1, 0, policy)
    for kind in ("goals", "media_goals"):
        for number, goal in enumerate(plan.get(kind, []), 1):
            target = directory / kind / f"goal_{number}"
            target.mkdir(parents=True, mode=0o700, exist_ok=True)
            write_artifact_file(target / "prompt.txt", (goal["prompt"] + "\n" + json.dumps(goal, ensure_ascii=False)).encode())
    return plan
