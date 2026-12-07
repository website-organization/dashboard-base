from app.build_artifact_layout import build_artifact_directory
from app.website_project_agents import phase_agent_instructions, phase_rule_names


def public_phase_rules(build, phase):
    if build is None or phase not in phase_rule_names:
        return None
    directory = build_artifact_directory(build.id, create=False)
    if directory.parent.name == "admin_aenderungen":
        if phase == 4:
            return None
        from app.admin_change_rules import admin_phase_instructions

        try:
            return admin_phase_instructions(directory, phase)
        except FileNotFoundError:
            return None
    root = directory.parent
    if not (root / "regeln" / phase_rule_names[phase] / "AGENTS.md").is_file():
        return None
    return phase_agent_instructions(phase, root)
