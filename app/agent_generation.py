from flask import current_app

from app.agent_cli import generate_changes
from app.agent_files import AgentFileLimitError, AgentResponseError, maximum_file_lines, maximum_file_text_bytes, maximum_line_characters
from app.agent_invalid_candidate import candidate_feedback
from app.generation_component_contracts import generation_component_contracts
from app.generation_feedback_context import generation_feedback_context
from app.original_catalogue_storage import load_original_catalogue
from app.rebuild_display_ranges import compact_display_materials
from app.rebuild_generation_plan import rebuild_generation_plan
from app.rebuild_static_aliases import planned_alias_entries
from app.source_brief import compact_source
from app.website_form_transfer import transferred_source
from app.website_planning_generation import validate_planned_page_changes
from app.website_planning_handoff import website_planning_handoff
from app.website_validation import SiteValidationError


def requested_changes(progress, workspace, brief, feedback):
    progress.verify()
    brief = {
        **website_planning_handoff(progress.state),
        "text_constant_policy": progress.state.get("text_constant_policy"),
        "panorama_bindings": progress.state.get("panorama_bindings", []),
        "catalog_bindings": progress.state.get("catalog_bindings", []),
        "map_bindings": progress.state.get("map_bindings", []),
        "interaction_bindings": progress.state.get("interaction_bindings", []),
        **brief,
        **generation_feedback_context(progress.state, feedback),
        "shared_component_contracts": generation_component_contracts(progress.state),
    }
    if brief.get("website_planning_contract"):
        brief["complete_original_website"] = compact_source(transferred_source(progress))
        brief["mapped_original_elements"] = load_original_catalogue(progress.state, progress.build_id)["items"]
    if "original_website" in brief:
        if progress.state.get("static_alias_policy") == 1:
            source = progress.state["source"]
            owners = {page["url"] for page in brief["original_website"]["pages"]}
            entries = planned_alias_entries(progress.state, source, brief["page_routes"])
            aliases = [plan for i, plan in entries.items() if source["pages"][i]["url"] in owners]
            if aliases:
                brief["static_alias_entries"] = aliases
        brief = compact_display_materials(brief, "media_library")
        brief["website_rebuild_plan"] = rebuild_generation_plan(progress.state, None)
    if feedback:
        if progress.state.get("repair_round", 0) >= 2 and "pipeline" not in progress.state:
            raise SiteValidationError(feedback)
        progress.save("REPAIRING", repair_round=progress.state.get("repair_round", 0) + 1)
    try:
        response = generate_changes(
            workspace,
            brief,
            binary=current_app.config["CODEX_BINARY"],
            authentication_directory=current_app.config.get("CODEX_HOME"),
            timeout=current_app.config["CODEX_TIMEOUT"],
        )
        return validate_planned_page_changes(progress.state, response, brief)
    except AgentFileLimitError as error:
        limits = {"bytes": maximum_file_text_bytes, "lines": maximum_file_lines, "longest_line": maximum_line_characters}
        issue = {"path": error.path, "code": "file-limits", "actual": error.actual, "limits": limits}
        invalid = candidate_feedback(workspace, error.path, {"step": "agent-output", "issues": [issue]})
        progress.save(progress.state.get("stage", "GENERATING"), last_invalid_output=invalid)
        raise SiteValidationError(invalid) from None
    except AgentResponseError as error:
        invalid = {"step": "agent-output", "issues": [{"path": error.path, "code": "invalid-file-response", "message": str(error)}]}
        raise SiteValidationError(candidate_feedback(workspace, error.path, invalid)) from None
