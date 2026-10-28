from app.job_action_required import JobActionRequired


class BankConfigurationError(JobActionRequired):
    pass


class BankProviderError(RuntimeError):
    pass


class BankAuthorizationRequired(BankProviderError, JobActionRequired):
    pass


class BankDataError(RuntimeError):
    pass


class BankSnapshotConflict(JobActionRequired):
    pass


class BankAlreadyRunning(RuntimeError):
    pass
