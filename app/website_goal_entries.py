import json
import re

from app.agent_files import AgentFileError, website_path
from app.source_text_formatting import format_project_files


def prepare_goal_entries(workspace, pages, completed):
    metadata = []
    for page in pages:
        website_path(page["path"])
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", page["id"]):
            raise AgentFileError("Seiten-Goal benötigt eine eindeutige sichere Seitenkennung", page["path"])
        metadata.append({"id": page["id"], "path": "/" + page["path"], "title": page["title"]})
    files = [
        {"path": "src/routes/part-" + str(index // 24) + ".json", "content": json.dumps(metadata[index : index + 24], ensure_ascii=False)}
        for index in range(0, len(metadata), 24)
    ]
    planned = {entry["path"] for entry in files}
    deleted = [name for name in workspace.inventory() if name.startswith("src/routes/part-") and name.endswith(".json") and name not in planned]
    deleted.extend(page["path"] for page in pages if page["path"] != "index.html" and (workspace.site / page["path"]).is_file())
    files.append(
        {
            "path": "index.html",
            "content": (
                '<!doctype html>\n<html lang="de">\n  <head>\n    <meta charset="utf-8" />\n'
                '    <meta name="viewport" content="width=device-width, initial-scale=1" />\n    <title>Website</title>\n  </head>\n'
                '  <body>\n    <div id="root"></div>\n    <script type="module" src="/src/main.tsx"></script>\n  </body>\n</html>\n'
            ),
        }
    )
    for start in range(0, len(files), 128):
        workspace.apply({"files": files[start : start + 128], "delete": deleted if start == 0 else []})
    format_project_files(workspace, [entry["path"] for entry in files])
