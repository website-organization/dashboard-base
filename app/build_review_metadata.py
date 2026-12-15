import json
from contextvars import ContextVar
from copy import deepcopy
from functools import wraps

from app.build_artifact_files import ArtifactOwnerMismatch, artifact_manifest
from app.phase_state_values import PhaseStateValues, reference_key

review_metadata_cache = ContextVar("review_metadata_cache", default=None)


def reuse_review_metadata(function):
    @wraps(function)
    def read(*arguments, **keywords):
        token = review_metadata_cache.set({})
        try:
            return function(*arguments, **keywords)
        finally:
            review_metadata_cache.reset(token)

    return read


def build_review_metadata(build):
    cache = review_metadata_cache.get()
    if cache is None:
        return load_build_review_metadata(build)
    key = (getattr(build, "id", id(build)), id(getattr(build, "review_summary", None)))
    if key not in cache:
        cache[key] = load_build_review_metadata(build)
    return cache[key]


def metadata_path(values, value, path):
    for key in path:
        while isinstance(value, dict) and set(value) == {reference_key}:
            reference = value[reference_key]
            if reference["kind"] != "json":
                return None
            value = json.loads(values.files.read(reference))
        if isinstance(value, list) and type(key) is int and 0 <= key < len(value):
            value = value[key]
            continue
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return values.unpack(value)


def restore_retry_generations(values, fields, result):
    for index, iteration in enumerate(result.get("pipeline", {}).get("rounds", [])):
        for key, phase in iteration.get("phases", {}).items():
            if "retry_generation" not in phase:
                path = ("pipeline", "rounds", index, "phases", key, "retry_generation")
                generation = metadata_path(values, fields, path)
                phase["retry_generation"] = generation if type(generation) is int and generation >= 0 else 0


def load_build_review_metadata(build):
    summary = getattr(build, "review_summary", None) or {}
    view = summary.get("job_view")
    if not summary.get("independent_website") or not isinstance(view, dict):
        return build.review or {}
    from app.website_phase_git_recovery import pending_git_restore

    if pending := pending_git_restore(build.id):
        return pending
    try:
        with artifact_manifest(build.id, create=False, snapshot=True) as (directory, manifest):
            state = manifest.get("state", {})
            if state.get("policy") == 2:
                values = PhaseStateValues(directory, manifest)
                fields = state["fields"]
                selected = {key: values.unpack(fields.get(key)) for key in ("request", "validated_release", "workflow_complete", "preview")}
                result = {**deepcopy(view), **summary, **selected}
                restore_retry_generations(values, fields, result)
                number = str(view.get("pipeline", {}).get("round"))
                inspection = result.get("phase_results", {}).get(number, {}).get("4", {})
                inspection["sampling_policy"] = metadata_path(values, fields, ("phase_results", number, "4", "sampling_policy"))
                return result
    except (FileNotFoundError, ArtifactOwnerMismatch):
        return {**view, **summary, "workflow_complete": False}
    return build.review or {}
