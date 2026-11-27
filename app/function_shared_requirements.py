from app.rebuild_generation_plan import rebuild_generation_plan
from app.source_function_inventory import inventory_digest
from app.source_routes import page_routes


def shared_page_requirements(review):
    if review.get("update_plan"):
        return {"shared_changes": review["update_plan"].get("shared_changes", [])}
    plan = rebuild_generation_plan(review, None)["plan"]
    shared = {"SCRIPT", "STYLESHEET", "NAVIGATION", "CSS"}
    return {
        "layout": plan["layout"],
        "groups": [entry for entry in plan["groups"] if entry["kind"].startswith("SHARED_") or entry["kind"] in shared],
    }


def page_presentation_plan(review, page_index):
    if review.get("update_plan"):
        original = review["source"]["pages"][page_index]
        path = page_routes(review["source"])[original["url"]]
        plan = next(entry for entry in review["update_plan"]["pages"] if entry["path"] == path)
        return inventory_digest(plan), plan
    plan = rebuild_generation_plan(review, page_index)["plan"]
    return review["rebuild_plan"]["pages"][str(page_index)]["record_sha256"], plan
