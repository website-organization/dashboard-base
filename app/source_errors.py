from app.job_action_required import JobActionRequired


class SourceUnavailable(RuntimeError):
    pass


class SourceFunctionUnavailable(JobActionRequired):
    pass
