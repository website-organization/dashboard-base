from copy import deepcopy

from app.function_plan_schema import function_plan_schema


def bound_function_plan_schema(inventory):
    schema = function_plan_schema()
    pages = inventory["pages"]
    capabilities = [entry for page in pages for entry in page["capabilities"]]
    capability = schema["properties"]["capabilities"]
    capability.update(minItems=len(capabilities), maxItems=len(capabilities))
    capability["items"]["properties"]["id"]["enum"] = [entry["id"] for entry in capabilities]
    case = schema["properties"]["cases"]["items"]["properties"]
    case["path"]["enum"] = sorted({path for page in pages for path in [page["path"], *page.get("additional_paths", [])]})
    step = case["steps"]["items"]
    ordinary = deepcopy(step)
    ordinary["properties"]["kind"]["enum"].remove("tour")
    choices = [ordinary]
    tours = [entry["id"] for entry in capabilities if entry["kind"] == "PANORAMA"]
    if tours:
        tour = deepcopy(step)
        tour["properties"]["kind"]["enum"] = ["tour"]
        tour["properties"]["value"]["enum"] = tours
        choices.append(tour)
    case["steps"]["items"] = {"anyOf": choices}
    return schema
