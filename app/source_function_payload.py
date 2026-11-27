from app.database import database
from app.function_map_protocol import requested_function_maps
from app.pipeline_failure_types import external_failure, round_failures
from app.presentation_context import presentation_paths
from app.source_function_catalogs import source_function_catalogs
from app.source_function_collections import source_function_collections
from app.source_function_downloads import source_function_downloads
from app.source_function_forms import source_function_forms
from app.source_function_inventory import inventory_digest
from app.source_function_tours import source_function_tours
from app.source_information_scope import source_information_scope


def source_function_payload(build, inventory, plan, page):
    try:
        information = (
            source_information_scope(build.review, page)
            if not build.update_request_id
            else {
                "paths": [page["path"]],
                "texts": [],
                "media": [],
            }
        )
    except round_failures as error:
        information = {"paths": [page["path"]], "texts": [], "media": []}
        execution = {**build.review["function_execution"]}
        execution["contract_findings"] = {
            **execution.get("contract_findings", {}),
            "information:" + str(page["source_page"]): [
                {
                    "path": page["path"],
                    "code": "check-not-executable",
                    "check": "information",
                    "message": str(error)[:4000],
                    "external": external_failure(error),
                },
            ],
        }
        build.review = {**build.review, "function_execution": execution}
        database.session.commit()
    payload = {
        "source_sha256": inventory["source_sha256"],
        "plan_sha256": inventory_digest(plan),
        "path": page["path"],
        "cases": plan["cases"],
        "information": information,
    }
    findings = []
    options = {
        "presentation": lambda: {"policy": 1, "paths": presentation_paths(build.review, page)},
        "tours": lambda: source_function_tours(build.review, plan, page),
        "downloads": lambda: source_function_downloads(build.review, plan, page),
        "forms": lambda: source_function_forms(build.review, plan, page),
        "maps": lambda: requested_function_maps(plan, page),
        "catalogs": lambda: source_function_catalogs(build.review, plan, page, build.id),
        "collections": lambda: source_function_collections(build.review, plan, page),
    }
    for name, prepare in options.items():
        try:
            value = prepare()
            if value and (name != "presentation" or value["paths"] is not None):
                payload[name] = value
        except round_failures as error:
            findings.append(
                {
                    "path": page["path"],
                    "code": "check-not-executable",
                    "check": name,
                    "message": str(error)[:4000],
                    "external": external_failure(error),
                }
            )
    if findings:
        execution = {**build.review["function_execution"]}
        execution["contract_findings"] = {**execution.get("contract_findings", {}), str(page["source_page"]): findings}
        build.review = {**build.review, "function_execution": execution}
        database.session.commit()
    return payload
