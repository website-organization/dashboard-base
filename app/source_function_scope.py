from pathlib import PurePosixPath


def page_function_files(workspace, path):
    root = str(PurePosixPath(path).with_suffix(""))
    return [
        {"path": name, "content": content.decode("utf-8")}
        for name, content in workspace.files(text_only=True).items()
        if name == path or name.endswith((".ts", ".css")) or name.startswith((root + "-part-", root + "-abschnitt-"))
    ]
