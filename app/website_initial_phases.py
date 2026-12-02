from copy import deepcopy

from app.original_catalogue_storage import load_original_catalogue
from app.source_capture_build import prepare_source_capture
from app.source_function_inventory import source_function_inventory
from app.source_initial_media import prepare_original_inputs
from app.source_process import collect_public_source
from app.website_design import prepare_website_design
from app.website_mapping import prepare_website_mapping
from app.website_mapping_functions import original_mapping_functions
from app.website_page_plans import prepare_website_page_plans
from app.website_project_implementation import implement_project


def initial_iteration_phase(progress, workspace, repository, phase):
    if phase == 0:
        if "source" not in progress.state:
            prepare_source_capture(progress, workspace, repository, workspace.root, collect_public_source)
        prepare_original_inputs(progress, workspace)
        return captured_iteration_data(progress)
    if phase == 5:
        return {"design": prepare_website_design(progress, workspace, [])["data"]}
    if phase == 6:
        return {"mapping": prepare_website_mapping(progress)["data"]}
    if phase == 1:
        plans = deepcopy(prepare_website_page_plans(progress)["data"])
        pages = [page["id"] for page in progress.state["website_planning"]["MAPPING"]["data"]["pages"]]
        plans["overall_plan"] = {"pages": pages, "plan": plans.get("pages", {}).get("__global__", {}).get("plan")}
        return {"page_plans": plans}
    if phase == 2:
        return implement_project(progress, workspace)
    raise ValueError("Unbekannte Phase der ersten Erstellungsschleife")


def captured_iteration_data(progress):
    source = progress.state["source"]
    catalogue = load_original_catalogue(progress.state, progress.build_id)
    return {"source": source, "inventory": source_function_inventory(source), "functions": original_mapping_functions(source, catalogue)}
