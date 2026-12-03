from app.technical_cleanup_release import technical_tooling
from app.technical_cleanup_steps import correction_step


def correct_technical_candidate(recorder, repository, workspace):
    number = recorder.state["run"]
    key = str(number) + ":correct"
    node = recorder.state["nodes"].get(key, {})
    if node.get("status") == "COMPLETED":
        recorder.finish(str(number) + ":round", "COMPLETED")
        return
    completed = [
        step
        for name, step in recorder.state["nodes"].items()
        if name.startswith(key + ":") and step.get("status") == "COMPLETED" and step.get("output_site_sha256")
    ]
    latest = max(completed, key=lambda step: step.get("finished_at") or "", default={})
    expected = latest.get("output_site_sha256") or node.get("input_site_sha256")
    tooling = technical_tooling(repository)
    if expected and (workspace.fingerprint() != expected or node.get("tooling_sha256") != tooling):
        recorder.finish(key, "BLOCKED", "Dateistand oder Werkzeuge seit Beginn der Korrektur verändert.")
        recorder.finish(str(number) + ":round", "BLOCKED", "Eine neue vollständige Werkzeugprüfung ist erforderlich.", restart_required=True)
        return
    recorder.begin(key)
    recorder.state["nodes"][key].update(
        strategy="DIRECT_MODEL", input_site_sha256=node.get("input_site_sha256") or workspace.fingerprint(), tooling_sha256=tooling
    )
    model = recorder.state["nodes"].get(key + ":model", {})
    if model.get("status") != "COMPLETED":
        findings = model.get("findings")
        if findings is None:
            findings = [
                value["data"]
                for name, value in recorder.state["nodes"].items()
                if name.startswith(str(number) + ":check:") and value.get("status") == "FAILED" and value.get("data")
            ]
        if findings:
            correction_step(recorder, repository, workspace, key + ":model", findings)
        else:
            recorder.not_required(key + ":model")
    if recorder.state["nodes"][key + ":model"].get("output_site_sha256"):
        correction_step(recorder, repository, workspace, key + ":format")
    recorder.finish(
        key,
        "COMPLETED",
        "Codekorrektur und Formatierung abgeschlossen; die nächste Werkzeugprüfung bestätigt den Erfolg.",
        persist=False,
    )
    recorder.finish(str(number) + ":round", "COMPLETED")
