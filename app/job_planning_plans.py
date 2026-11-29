import json

from sqlalchemy import select

from app.build_artifact_records import artifact_records
from app.database import database
from app.job_rebuild_planning import planning_inputs
from app.job_test_planning import test_planning_inputs, test_scope_content
from app.models import JobReport


def live_scope_plan(build, review, number, key):
    state, _, _ = planning_inputs(build, review, number)
    summary = state.get("pages", {}).get(key, {})
    if not summary.get("input_sha256"):
        return None
    rows = artifact_records("plans", build.id, input_sha256=summary["input_sha256"])
    row = next((row for row in rows if row.page_index == (-1 if key == "global" else int(key))), None)
    return json.dumps(row.record["plan"], ensure_ascii=False, indent=2) if row else None


def scope_plan(build, review, number, key, test=False):
    content = test_scope_content(build, review, number, key) if test else live_scope_plan(build, review, number, key)
    if content is not None:
        return content
    number = f"test:{number}" if test else str(number)
    reference = database.session.scalar(select(JobReport.report["_planning_plans"][str(number)][key]).where(JobReport.build_id == build.id))
    if type(reference) is int:
        return database.session.scalar(select(JobReport.report["_planning_documents"][reference].astext).where(JobReport.build_id == build.id))
    return reference


def pack_planning_contents(contents):
    documents, references, indices = [], {}, {}
    for number, scopes in contents.items():
        references[number] = {}
        for key, content in scopes.items():
            if content not in indices:
                indices[content] = len(documents)
                documents.append(content)
            references[number][key] = indices[content]
    return {"_planning_plans": references, "_planning_documents": documents}


def archive_planning_contents(build, review):
    result, serialized = {}, {}
    rows = {(row.input_sha256, row.page_index): row for row in artifact_records("plans", build.id)}
    for entry in review.get("pipeline", {}).get("rounds", []):
        number = entry["number"]
        test_state, _ = test_planning_inputs(build, review, number)
        if test_state.get("pages"):
            result[f"test:{number}"] = {key: json.dumps(plan, ensure_ascii=False, indent=2) for key, plan in test_state["pages"].items()}
        state, _, _ = planning_inputs(build, review, number)
        contents = {}
        for key, value in state.get("pages", {}).items():
            identity = value.get("input_sha256"), -1 if key == "global" else int(key)
            row = rows.get(identity)
            if value.get("status") == "PLANNED" and row is not None:
                if identity not in serialized:
                    serialized[identity] = json.dumps(row.record["plan"], ensure_ascii=False, indent=2)
                contents[key] = serialized[identity]
        if contents:
            result[str(number)] = contents
    return result
