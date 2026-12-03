import json
from pathlib import PurePosixPath

from app.technical_cleanup_diagnostics import changed_sources
from app.technical_cleanup_model import correct_model_candidate
from app.technical_cleanup_tools import technical_tool
from app.website_snapshot import saved_response
from app.website_source_formatting import managed_source_paths


def correction_step(recorder, repository, workspace, task, findings=None):
    if recorder.state["nodes"].get(task, {}).get("status") == "COMPLETED":
        return
    if findings is not None and getattr(repository, "independent", False):
        from app.technical_cleanup_direct import correct_project_directly

        return correct_project_directly(recorder, repository, workspace, task, findings)
    recorder.begin(task)
    progress = recorder.progress
    before = workspace.files()
    if findings is not None:
        result = correct_model_candidate(progress, repository, workspace, findings)
    else:
        result = technical_tool(repository, workspace, progress, "autofix")
        protected = managed_source_paths(progress.state)
        allowed = {".html", ".css", ".ts", ".tsx", ".json", ".svg", ".txt"}
        files = [
            {"path": name, "content": (repository.site / name).read_text()}
            for name in workspace.inventory()
            if PurePosixPath(name).suffix in allowed and name not in protected
            if (repository.site / name).is_file() and (repository.site / name).read_bytes() != before[name]
        ]
        if files and not getattr(repository, "independent", False):
            workspace.apply({"files": files, "delete": []})
    changes = changed_sources(before, workspace.files())
    repository.receive(workspace)
    recorder.finish(
        task,
        "COMPLETED",
        json.dumps({"result": result, "changes": changes}, ensure_ascii=False, indent=2),
        checkpoint={"response": saved_response(workspace, progress.state.get("base_names", []))},
        output_site_sha256=workspace.fingerprint(),
    )
