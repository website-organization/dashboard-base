import hashlib
import json
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from datetime import UTC, datetime
from uuid import uuid4

from flask import g

from app.agent_assessment import assess_source_functions
from app.assessment_context import phase_assessments
from app.pipeline_round_actions import record_round_action
from app.website_project_agents import phase_agent_instructions

inspection_trace = ContextVar("inspection_trace", default=None)


@contextmanager
def inspection_recording(sink):
    token = inspection_trace.set(sink)
    try:
        yield
    finally:
        inspection_trace.reset(token)


def inspection_update(**values):
    sink = inspection_trace.get()
    if sink:
        sink(None, values)


def assess_inspection(prompt, schema, images=(), **options):
    options.setdefault("model", "gpt-6-luna")
    options.setdefault("reasoning_effort", "high")
    prompt = {**prompt, "phase_rules": getattr(g, "website_inspection_rules", None) or phase_agent_instructions(4)}
    sink, identifier = inspection_trace.get(), uuid4().hex

    def observe(**values):
        if sink:
            sink(identifier, values)

    previous_response = options.pop("response_observer", None)
    previous_request = options.pop("request_observer", None)

    def response(raw):
        observe(output=raw)
        if previous_response:
            previous_response(raw)

    def request(raw):
        observe(request=raw)
        if previous_request:
            previous_request(raw)

    observe(
        status="RUNNING",
        inspection_stage=prompt.get("inspection_stage", "CHECK"),
        label=prompt.get("area")
        or (
            "Playwright-Prüfschritte"
            if "website_files" in prompt
            else "Bildprüfung"
            if images or options.get("image_documents")
            else "Zusammenfassung"
        ),
        page=prompt.get("target", {}).get("page", {}).get("path"),
        sample=prompt.get("context", {}).get("sample") or prompt.get("target", {}).get("sample"),
        started_at=datetime.now(UTC).isoformat(),
        model=options["model"],
        reasoning_effort=options["reasoning_effort"],
        prompt=json.dumps(prompt, ensure_ascii=False, indent=2),
        schema=json.dumps(schema, ensure_ascii=False, indent=2),
        images=[
            {"index": index, "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
            for index, content in enumerate([*images, *options.get("image_documents", ())])
        ],
    )
    try:
        with phase_assessments(None):
            result = assess_source_functions(
                prompt, schema, images, **{**options, "app_server": True, "response_observer": response, "request_observer": request}
            )
        observe(status="COMPLETED", finished_at=datetime.now(UTC).isoformat())
        return result
    except BaseException as error:
        observe(status="FAILED", error=str(error), finished_at=datetime.now(UTC).isoformat())
        raise


def save_inspection_trace(progress, area, identifier, values):
    number = progress.state["pipeline"]["round"]
    generation = progress.state["pipeline"]["rounds"][-1]["phases"]["4"].get("retry_generation", 0)
    trace = deepcopy(progress.state.get("inspection_model_calls", {}))
    if trace.get("round") != number or trace.get("generation") != generation:
        trace = {"round": number, "generation": generation, "areas": {}}
    calls = trace["areas"].setdefault(area, [])
    partial = trace.setdefault("progress", {}).setdefault(area, {})
    if identifier is None:
        partial.update(values)
    else:
        entry = next((entry for entry in calls if entry["id"] == identifier), None)
        if entry is None:
            entry = {"id": identifier}
            calls.append(entry)
        entry.update(values)
    phase = progress.state["pipeline"]["rounds"][-1]["phases"]["4"]
    action = next((entry for entry in phase.get("actions", []) if entry["name"] == "inspection:" + area), {})
    result = progress.state.get("phase_results", {}).get(str(number), {}).get("4", {}).get("areas", {}).get(area, {})
    sample = result.get("sample") or next((call["sample"] for call in calls if call.get("sample")), None)
    reason = json.dumps({**partial, **result, "sample": sample, "model_calls": calls}, ensure_ascii=False)
    record_round_action(
        progress,
        4,
        "inspection:" + area,
        action.get("status", "RUNNING"),
        reason=reason,
        checkpoint={"inspection_model_calls": trace, "inspection_updated_at": datetime.now(UTC).isoformat()},
    )
