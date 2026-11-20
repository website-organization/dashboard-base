import re


def presentation_failure_details(view):
    value = view.get("information_geometry")
    fields = {"path", "expected_top", "actual_top", "expected_height", "actual_height", "expected_width", "actual_width"}
    if view.get("information_error") != "FUNCTION_PRESENTATION_CHANGED_DURING_CAPTURE" or not isinstance(value, dict) or set(value) != fields:
        return ""
    if not isinstance(value["path"], str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./-]{0,149}", value["path"]):
        return ""
    if ".." in value["path"].split("/") or value["expected_width"] != view.get("width"):
        return ""
    if any(type(value[key]) is not int or not 0 <= value[key] <= 100000 for key in fields - {"path"}):
        return ""
    return (
        f": {value['path']}; Höhe {value['expected_height']}→{value['actual_height']}; "
        f"Scrollposition {value['expected_top']}→{value['actual_top']}; Breite {value['expected_width']}→{value['actual_width']}"
    )
