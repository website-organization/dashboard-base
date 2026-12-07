import json
from copy import deepcopy
from datetime import UTC, datetime

from app.agent_assessment import assess_source_functions
from app.build_artifact_files import write_artifact_file
from app.website_project_results import project_phase_directory


def change_time():
    return datetime.now(UTC).isoformat()


def save_change(progress, **values):
    state = deepcopy(progress.state.get("admin_change", {}))
    state.update(values)
    progress.save("ADMIN_CHANGE", admin_change=state, admin_change_updated_at=change_time())


def assess_change(progress, workspace, phase, prompt, schema, images=()):
    calls = deepcopy(progress.state.get("admin_change", {}).get("calls", {}))
    entries = calls.setdefault(str(phase), [])
    directory = project_phase_directory(workspace.directory, 1, phase, progress.state["pipeline"]["policy"]) / "modellaufrufe"
    directory = directory / f"aufruf_{len(entries) + 1}"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    entry = {"prompt": json.dumps(prompt, ensure_ascii=False), "status": "RUNNING", "started_at": change_time()}
    entries.append(entry)

    def update(**values):
        entry.update(values)
        if "prompt" in values:
            write_artifact_file(directory / "prompt.txt", values["prompt"].encode())
        if "output" in values:
            write_artifact_file(directory / "antwort.txt", values["output"].encode())
        save_change(progress, calls=calls)

    update(prompt=entry["prompt"])
    try:
        image_options = {"image_documents": images, "document_input": True} if len(images) > 8 else {"images": images}
        result = assess_source_functions(
            prompt,
            schema,
            **image_options,
            app_server=True,
            request_observer=lambda value: update(prompt=value),
            response_observer=lambda value: update(output=value),
            maximum_result_bytes=1048576,
        )
    except Exception as error:
        update(status="FAILED", finished_at=change_time(), error=str(error))
        raise
    update(status="COMPLETED", finished_at=change_time())
    return result
