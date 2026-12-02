import hashlib
from pathlib import PurePosixPath

from app.function_source_dependencies import source_dependency_names
from app.source_text_constants import rendered_source_files


def page_function_files(workspace, path, bindings=()):
    root = str(PurePosixPath(path).with_suffix(""))
    protected = {name for binding in bindings for name in binding["files"]}
    files = workspace.files(text_only=True)
    roots = [name for name in files if name == path or name.startswith((root + "-part-", root + "-abschnitt-"))]
    selected = source_dependency_names(files, roots)
    rendered = rendered_source_files(files)
    return [
        {"path": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(), "prepared": True}
        if name in protected or name.startswith("source-texts/")
        else {"path": name, "content": rendered[name].decode("utf-8")}
        for name, content in files.items()
        if name in selected
    ]
