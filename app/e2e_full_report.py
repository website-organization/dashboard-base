import json

from flask import Response, stream_with_context
from sqlalchemy import func

from app.database import database
from app.e2e_execution_logs import execution_log_query
from app.e2e_run_details import e2e_run_details
from app.models import JobLog


def full_report_response(identifier):
    data = e2e_run_details(identifier)
    query = execution_log_query(identifier)
    through = database.session.scalar(query.with_only_columns(func.max(JobLog.id))) or 0

    def content():
        yield json.dumps(data, ensure_ascii=False, indent=2)[:-1] + ',"execution_logs":{"items":['
        rows = database.session.scalars(query.where(JobLog.id <= through).order_by(JobLog.id).execution_options(yield_per=200, stream_results=True))
        count, separator = 0, ""
        try:
            for row in rows:
                yield separator + json.dumps({"event": row.event, "created_at": row.created_at.isoformat()}, ensure_ascii=False)
                count, separator = count + 1, ",\n"
        finally:
            rows.close()
        yield f'],"count":{count},"through_id":{through},"complete":true}}}}'

    response = Response(stream_with_context(content()), mimetype="application/json")
    response.headers.set("Content-Disposition", "attachment", filename="e2e-bericht-" + identifier + ".json")
    response.headers["Cache-Control"] = "no-store"
    return response
