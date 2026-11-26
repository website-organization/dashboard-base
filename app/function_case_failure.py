import json


def failed_case_expectation(result, cases):
    case = cases.get(result.get("id"))
    step = result.get("failed_step")
    if case is None or type(step) is not int or not 0 <= step < len(case.get("steps", [])):
        return ""
    return "; Prüfschritt " + str(step + 1) + ": " + json.dumps(case["steps"][step], ensure_ascii=False)
