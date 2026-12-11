import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from app.agent_files import website_path, website_text
from app.build_artifact_files import write_artifact_file
from app.source_text_formatting import format_project_files


def formatted_goal_files(workspace, files, *, original_texts=False):
    with TemporaryDirectory(prefix="goal-format-", dir=workspace.root) as directory:
        site = Path(directory)
        for name in ("justfile", ".prettierrc.json"):
            write_artifact_file(site / name, (workspace.site / name).read_bytes())
        (site / "node_modules").symlink_to((workspace.site / "node_modules").resolve(), target_is_directory=True)
        for entry in files:
            name = website_path(entry["path"])
            target = site / name
            target.parent.mkdir(parents=True, exist_ok=True)
            write_artifact_file(target, website_text(entry["content"]))
        format_project_files(SimpleNamespace(root=site, site=site), [entry["path"] for entry in files])
        result = []
        for entry in files:
            content = (site / entry["path"]).read_text()
            website_text(content)
            if original_texts and entry["path"].endswith(".json") and json.loads(content) != json.loads(entry["content"]):
                raise ValueError("Formatierung hat einen Originaltext verändert")
            result.append({**entry, "content": content})
        return result
