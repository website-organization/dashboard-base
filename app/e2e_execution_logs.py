from sqlalchemy import select

from app.models import Job, JobLog


def execution_log_query(identifier):
    query = select(JobLog).join(Job, Job.id == JobLog.job_id)
    if identifier.startswith("lead-"):
        return query.where(Job.id == int(identifier.removeprefix("lead-")), Job.kind == "ADMIN_TEST", Job.payload["suite"].as_string() == "lead-flow")
    run_id = identifier.removeprefix("website-")
    return query.where(Job.kind == "MOCK_RUN", Job.deduplication_key == "mock-run:" + run_id, Job.payload == {"run_id": run_id})
