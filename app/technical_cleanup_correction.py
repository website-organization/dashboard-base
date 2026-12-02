import json
from pathlib import PurePosixPath

from app.agent_generation import requested_changes
from app.technical_cleanup_diagnostics import changed_sources
from app.technical_cleanup_release import technical_tooling
from app.technical_cleanup_tools import technical_tool
from app.website_snapshot import saved_response
from app.website_source_formatting import managed_source_paths


def correct_technical_candidate(recorder, repository, workspace):
    progress = recorder.progress
    number = recorder.state["run"]
    key = str(number) + ":correct"
    node = recorder.state["nodes"].get(key, {})
    if node.get("status") == "COMPLETED":
        recorder.finish(str(number) + ":round", "COMPLETED")
        return
    previous = recorder.state["nodes"].get(str(number - 1) + ":correct", {})
    strategy = node.get("strategy") or ("MODEL" if previous.get("strategy") == "AUTO" else "AUTO")
    task = key + ":" + strategy.lower()
    completed = recorder.state["nodes"].get(task, {})
    expected = completed.get("output_site_sha256") or node.get("input_site_sha256")
    tooling = technical_tooling(repository)
    if expected and (workspace.fingerprint() != expected or node.get("tooling_sha256") != tooling):
        recorder.finish(key, "BLOCKED", "Dateistand oder Werkzeuge seit Beginn der Korrektur verändert.")
        recorder.finish(str(number) + ":round", "BLOCKED", "Eine neue vollständige Werkzeugprüfung ist erforderlich.")
        return
    recorder.begin(key)
    recorder.state["nodes"][key].update(
        strategy=strategy, input_site_sha256=node.get("input_site_sha256") or workspace.fingerprint(), tooling_sha256=tooling
    )
    if recorder.state["nodes"].get(task, {}).get("status") != "COMPLETED":
        recorder.begin(task)
        before = workspace.files()
        protected = managed_source_paths(progress.state)
        allowed = {".html", ".css", ".ts", ".tsx", ".json", ".svg", ".txt"}
        if strategy == "AUTO":
            result = technical_tool(repository, workspace, progress, "autofix")
            files = [
                {"path": name, "content": (repository.site / name).read_text()}
                for name in workspace.inventory()
                if PurePosixPath(name).suffix in allowed and name not in protected
                if (repository.site / name).is_file() and (repository.site / name).read_bytes() != before[name]
            ]
            if files and not getattr(repository, "independent", False):
                workspace.apply({"files": files, "delete": []})
        else:
            findings = [
                value["data"]
                for name, value in recorder.state["nodes"].items()
                if name.startswith(str(number) + ":check:") and value.get("status") == "FAILED" and value.get("data")
            ]
            feedback = {"step": "technical_cleanup", "issues": [{"path": "Website", "code": "technical-errors", "details": findings}]}
            brief = {
                **progress.brief,
                "current_website": progress.state.get("update_source", progress.state.get("source")),
                "update_plan": progress.state.get("update_plan"),
                "validation_feedback": feedback,
                "task": "Behebe ausschließlich die konkret gemeldeten Lint-, TypeScript-, Format- und Dateigrenzenfehler. "
                "Erhalte Design, Seitenzuordnung, Inhalte, Medien und Besucherfunktionen. Ändere keine Konfigurationen, Prüfregeln "
                "oder vorbereiteten geschützten Module. Unterdrücke keine Regeln oder Fehler. Liefere nur die notwendigen Codeänderungen.",
            }
            if getattr(repository, "independent", False):
                from app.website_project_cleanup import project_technical_changes

                response = project_technical_changes(progress, workspace, feedback)
            else:
                response = requested_changes(progress, workspace, brief, None)
            names = {entry["path"] for entry in response["files"]} | set(response["delete"])
            if response.get("media") or names.intersection(protected) or any(PurePosixPath(name).suffix not in allowed for name in names):
                raise ValueError("Technische Korrektur darf keine Medien oder vorbereiteten geschützten Module verändern")
            if any(PurePosixPath(name).suffix == ".html" for name in response["delete"]):
                raise ValueError("Technische Korrektur darf keine Seiten entfernen")
            if any(PurePosixPath(name).suffix == ".html" and name not in before for name in names):
                raise ValueError("Technische Korrektur darf keine zusätzlichen Seiten anlegen")
            if getattr(repository, "independent", False):
                from app.rebuild_source_projection import planned_original_source
                from app.website_project_materials import provide_project_texts

                provide_project_texts(workspace, planned_original_source(progress.state), response)
            workspace.apply({"files": response["files"], "delete": response["delete"]})
            result = {"method": "MODEL"}
        changes = changed_sources(before, workspace.files())
        repository.receive(workspace)
        recorder.finish(
            task,
            "COMPLETED",
            json.dumps({"result": result, "changes": changes}, ensure_ascii=False, indent=2),
            checkpoint={"response": saved_response(workspace, progress.state.get("base_names", []))},
            output_site_sha256=workspace.fingerprint(),
        )
    recorder.finish(
        key,
        "COMPLETED",
        "Korrekturversuch abgeschlossen; ausschließlich die nächste Werkzeugprüfung entscheidet über den Erfolg.",
        persist=False,
    )
    recorder.finish(str(number) + ":round", "COMPLETED")
