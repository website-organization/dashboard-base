def function_execution(coverage, path, name):
    file = coverage.get("files", {}).get(path, {})
    function = file.get("functions", {}).get(name, {})
    contexts = file.get("contexts", {})
    executed = function.get("executed_lines", [])
    return {
        "available": bool(function),
        "executed_lines": executed,
        "executed_by": sorted({context for line in executed for context in contexts.get(str(line), []) if context}),
        "coverage": function.get("summary"),
        "missing_lines": function.get("missing_lines", []),
        "missing_branches": function.get("missing_branches", []),
    }
