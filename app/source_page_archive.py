import os

from app.build_artifact_files import json_artifact, write_artifact_file
from app.source_archive_manifest import open_source_archive
from app.source_page_goal import page_capture_directory


def merge_page_archives(coordinator, directory):
    resources = {}
    number = coordinator.progress.state.get("pipeline", {}).get("round", 1)
    for key, goal in coordinator.goals.items():
        if not goal.get("state", {}).get("source", {}).get("pages"):
            continue
        root = page_capture_directory(coordinator.progress.build_id, number, key)
        _, manifest, _ = open_source_archive(root)
        for entry in manifest["resources"]:
            resources[entry["key"]] = entry
            filename = entry["sha256"] + ".body"
            if not (directory / filename).exists():
                os.link(root / filename, directory / filename, follow_symlinks=False)
    manifest = {"version": 1, "bytes": sum(entry["bytes"] for entry in resources.values()), "resources": list(resources.values())}
    write_artifact_file(directory / "index.json", json_artifact(manifest))
    return coordinator.source()
