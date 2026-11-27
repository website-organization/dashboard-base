from app.function_map_protocol import requested_function_maps
from app.presentation_context import presentation_paths
from app.source_function_catalogs import source_function_catalogs
from app.source_function_collections import source_function_collections
from app.source_function_downloads import source_function_downloads
from app.source_function_forms import source_function_forms
from app.source_function_inventory import inventory_digest
from app.source_function_tours import source_function_tours
from app.source_information_scope import source_information_scope


def source_function_payload(build, inventory, plan, page):
    payload = {
        "source_sha256": inventory["source_sha256"],
        "plan_sha256": inventory_digest(plan),
        "path": page["path"],
        "cases": plan["cases"],
        "information": source_information_scope(build.review, page)
        if not build.update_request_id
        else {"paths": [page["path"]], "texts": [], "media": []},
    }
    paths = presentation_paths(build.review, page)
    if paths is not None:
        payload["presentation"] = {"policy": 1, "paths": paths}
    options = {
        "tours": source_function_tours(build.review, plan, page),
        "downloads": source_function_downloads(build.review, plan, page),
        "forms": source_function_forms(build.review, plan, page),
        "maps": requested_function_maps(plan, page),
        "catalogs": source_function_catalogs(build.review, plan, page, build.id),
        "collections": source_function_collections(build.review, plan, page),
    }
    payload.update({key: value for key, value in options.items() if value})
    return payload
