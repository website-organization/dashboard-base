import hashlib
from pathlib import PurePosixPath


def page_function_files(workspace, path, bindings=()):
    root = str(PurePosixPath(path).with_suffix(""))
    protected = {name for binding in bindings for name in binding["files"]}
    return [
        {"path": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(), "prepared": True}
        if name in protected
        else {"path": name, "content": content.decode("utf-8")}
        for name, content in workspace.files(text_only=True).items()
        if name == path or name.endswith((".ts", ".css")) or name.startswith((root + "-part-", root + "-abschnitt-"))
    ]
