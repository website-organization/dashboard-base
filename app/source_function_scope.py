from pathlib import PurePosixPath
import hashlib

from app.function_source_dependencies import source_dependency_names


def page_function_files(workspace, path, bindings=()):
    root = str(PurePosixPath(path).with_suffix(""))
    protected = {name for binding in bindings for name in binding["files"]}
    files = workspace.files(text_only=True)
    roots = [name for name in files if name == path or name.startswith((root + "-part-", root + "-abschnitt-"))]
    selected = source_dependency_names(files, roots)
    return [
        {"path": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(), "prepared": True}
        if name in protected
        else {"path": name, "content": content.decode("utf-8")}
        for name, content in files.items()
        if name in selected
    ]
