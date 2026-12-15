from concurrent.futures import as_completed
from copy import deepcopy

from flask import current_app, g

from app.database import database
from app.goal_executor import MappingExecutor
from app.pipeline_failure_types import external_failure
from app.website_mapping_policy import mapping_batch_size
from app.website_mapping_response import mapping_response_diagnostic
from app.website_mapping_resume import resume_mapping_batches
from app.website_planning_state import record_planning_findings, save_stage


def assign_mapping_batches(progress, stage, context, catalogue, assign):
    items = catalogue["items"]
    checkpoints, stage, known, corrections, findings, completed, references, pending = resume_mapping_batches(progress, stage, items)
    application = current_app._get_current_object()
    envelope = deepcopy(g.get("job_envelope"))

    class BatchProgress:
        def verify(self):
            try:
                progress.verify()
            finally:
                database.session.remove()

    def run(batch):
        with application.app_context():
            if envelope:
                g.job_envelope = deepcopy(envelope)
            return assign(BatchProgress(), context, batch)

    failure = None
    with MappingExecutor() as executor:
        futures = {executor.submit(run, batch): index for index, batch in pending}
        for future in as_completed(futures):
            progress.verify()
            index = futures[future]
            try:
                result = future.result()
            except Exception as error:
                expected = [entry["id"] for entry in items[index * mapping_batch_size : (index + 1) * mapping_batch_size]]
                diagnostic = getattr(error, "mapping_diagnostic", None) or mapping_response_diagnostic(None, expected, error)
                failures = {**stage.get("batch_failures", {}), f"elements:{index}": {"batch": index + 1, **diagnostic}}
                stage = save_stage(progress, "MAPPING", stage, batch_failures=failures)
                failure = error if external_failure(error) else failure or error
                continue
            key = f"elements:{index}"
            references[key] = checkpoints.store(key, result)
            known.update({entry["id"]: entry for entry in result["elements"]})
            corrections.extend(result["corrections"])
            findings.extend(result["findings"])
            completed.add(key)
            stage = save_stage(
                progress,
                "MAPPING",
                stage,
                current_page=None,
                current_batch=index + 1,
                batch_results=dict(references),
                completed_batches=sorted(completed),
                batch_failures={key: entry for key, entry in stage.get("batch_failures", {}).items() if key != f"elements:{index}"},
            )
    if findings:
        record_planning_findings(progress, "MAPPING", findings)
    if failure:
        failure.validation_errors = [
            f"Paket {entry['batch']}: {error}" for entry in stage.get("batch_failures", {}).values() for error in entry["errors"]
        ]
        raise failure
    return {**stage, "data": {**stage["data"], "elements": known, "functions": context["functions"], "corrections": corrections}}, known
