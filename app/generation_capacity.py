from app.generation_scope import generation_paths
from app.rebuild_static_aliases import static_alias_planning_policy
from app.source_function_inventory import inventory_digest
from app.source_preservation import SourceFunctionUnavailable
from app.source_text_structure_storage import prepare_original_text_structure
from app.website_limits import maximum_website_files


def generation_capacity(review, inventory, source=None):
    required = set(generation_paths(review, 0, len(review["source"]["pages"]), source))
    minimum = len(set(inventory) | required)
    return {
        "policy": 1,
        "source_sha256": inventory_digest(review["source"]),
        "status": "MINIMUM_FITS" if minimum <= maximum_website_files else "EXCEEDED",
        "maximum_website_files": maximum_website_files,
        "existing_files": len(inventory),
        "required_html_files": len(required),
        "minimum_required_files": minimum,
        "remaining_files": maximum_website_files - minimum,
        "additional_generated_files_included": False,
    }


def prepare_generation_capacity(progress, workspace, source=None):
    prepare_original_text_structure(progress)
    review = {**progress.state, **static_alias_planning_policy(progress.state)}
    capacity = generation_capacity(review, workspace.inventory(), source)
    if capacity["status"] == "EXCEEDED":
        reason = (
            f"Der Nachbau benötigt mindestens {capacity['minimum_required_files']} Dateien; "
            f"erlaubt sind {capacity['maximum_website_files']}. Zusätzliche erzeugte CSS-/TypeScript-Dateien sind noch nicht enthalten."
        )
        progress.save("SOURCE_REVIEW", generation_capacity=capacity, source_review=reason, source_review_step="website_capacity")
        raise SourceFunctionUnavailable(reason)
    if capacity != progress.state.get("generation_capacity"):
        progress.save(progress.state["stage"], generation_capacity=capacity)
    return capacity
