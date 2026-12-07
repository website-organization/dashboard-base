import json

from app.agent_files import AgentFileError
from app.original_catalogue_storage import load_original_catalogue
from app.rebuild_source_projection import apply_original_projection, native_original_projection
from app.source_function_inventory import inventory_digest
from app.source_text_constants import constant_files, constant_marker
from app.source_text_formatting import format_project_texts
from app.website_planning_routes import designed_original_paths


def prepare_project_materials(progress):
    catalogue = load_original_catalogue(progress.state, progress.build_id)
    raw = progress.state["source"]
    projection = native_original_projection(raw, catalogue)
    projection["target_paths"] = designed_original_paths(progress.state)
    source = apply_original_projection(raw, projection)
    prepared = {"round": progress.state["pipeline"]["round"], "source_sha256": inventory_digest(raw), "source": source}
    progress.save("IMPLEMENTATION_INPUTS", project_generation_source=prepared)
    return source


def provide_project_texts(workspace, source, response):
    files = {}
    for entry in response["files"]:
        if not entry["path"].endswith(".html"):
            continue
        for marker in constant_marker.finditer(entry["content"]):
            kind, page, first, last = marker.groups()
            index, start = int(page), int(first)
            if index >= len(source["pages"]):
                raise AgentFileError("Textreferenz gehört zu keiner aktuellen Quellseite", entry["path"])
            texts = source["pages"][index]["text"]
            end = int(last) if last is not None else start + 1
            if kind == "text" and last is not None or kind != "text" and last is None or not 0 <= start < end <= len(texts):
                raise AgentFileError("Textreferenz benötigt ihre vollständigen aktuellen Originalabsätze", entry["path"])
            for position in range(start, end):
                for constant in constant_files(index, position, texts[position]):
                    files[constant["path"]] = constant
    changed = []
    for name, entry in files.items():
        path = workspace.site / name
        try:
            if path.is_file() and json.loads(path.read_text()) == json.loads(entry["content"]):
                continue
        except (ValueError, UnicodeError):
            pass
        changed.append(entry)
    for start in range(0, len(changed), 128):
        workspace.apply({"files": changed[start : start + 128], "delete": []}, original_texts=True)
    format_project_texts(workspace, files)
