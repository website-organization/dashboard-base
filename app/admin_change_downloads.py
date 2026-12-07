import hashlib
from pathlib import PurePosixPath

from app.agent_files import download_extensions, media_extensions, website_path
from app.download_filename import valid_download_filename
from app.preview_address import preview_url
from app.website_browser_downloads import bind_browser_downloads


def change_downloads(workspace):
    paths = [name for name in workspace.inventory() if PurePosixPath(name).suffix.lower() in download_extensions | media_extensions]
    return {f"change:download-{index}": {"id": f"change:download-{index}", "path": name} for index, name in enumerate(paths, 1)}


def bind_change_downloads(workspace, program, requested, available):
    selected = {}
    for entry in requested:
        identifier, filename = entry["id"], entry["filename"]
        if identifier in selected or identifier not in available or not valid_download_filename(filename):
            raise ValueError("Downloadprüfung benötigt eine eindeutige aktuelle Datei und ihren erwarteten Dateinamen")
        path = website_path(available[identifier]["path"], media=True)
        content = (workspace.site / path).read_bytes()
        selected[identifier] = {
            "id": identifier,
            "path": path,
            "filename": filename,
            "source_url": preview_url(workspace.slug) + "/" + path,
            "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
        }
    return bind_browser_downloads(program, selected)
