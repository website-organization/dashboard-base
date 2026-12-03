from app.technical_cleanup_diagnostics import tool_diagnostics
from app.technical_cleanup_release import technical_tooling
from app.technical_cleanup_tools import technical_tool, tool_names


def check_technical_candidate(recorder, repository, workspace):
    number = str(recorder.state["run"])
    key = number + ":check"
    node = recorder.state["nodes"].get(key, {})
    baseline = workspace.fingerprint()
    tooling = technical_tooling(repository)
    run = recorder.state["nodes"][number + ":round"]
    if not node.get("started_at"):
        run.update(site_sha256=baseline, tooling_sha256=tooling)
    elif run.get("site_sha256") != baseline or run.get("tooling_sha256") != tooling:
        recorder.finish(key, "BLOCKED", "Dateistand oder Werkzeuge wurden während der unterbrochenen Prüfung verändert.")
        recorder.finish(number + ":round", "BLOCKED", "Prüfung benötigt einen neuen konsistenten Durchlauf.", restart_required=True)
        return None
    if node.get("status") in {"PASSED", "FAILED"}:
        return node["status"] == "PASSED"
    recorder.begin(key)
    results = []
    for name in tool_names:
        tool_key = key + ":" + name
        previous = recorder.state["nodes"].get(tool_key, {})
        if previous.get("status") in {"PASSED", "FAILED"}:
            results.append(previous["data"])
            continue
        recorder.begin(tool_key)
        result = technical_tool(repository, workspace, recorder.progress, name)
        if workspace.fingerprint() != baseline or technical_tooling(repository) != tooling:
            raise ValueError("Technische Prüfung hat ihren eingefrorenen Dateistand oder ihre Werkzeuge verändert")
        results.append(result)
        recorder.finish(tool_key, result["status"], tool_diagnostics(result), data=result)
    passed = all(result["status"] == "PASSED" for result in results)
    recorder.finish(key, "PASSED" if passed else "FAILED", "Alle Prüfbereiche bestanden." if passed else "Konkrete Werkzeugbefunde liegen vor.")
    return passed
