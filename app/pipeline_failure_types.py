from app.agent_errors import (
    CodexAuthenticationRequired,
    CodexConfigurationError,
    CodexExecutionError,
    CodexModelUnavailable,
    CodexOutputLimit,
    CodexTimeout,
    CodexUnavailable,
    CodexUsageLimit,
)
from app.job_action_required import JobActionRequired
from app.media_process import MediaHttpUnavailable, MediaUnavailable
from app.runner_commands import RunnerCommandError
from app.source_errors import SourceFunctionUnavailable, SourceUnavailable
from app.website_publication import PublicationUnavailable
from app.worker import IntegrationUnavailable


class PipelinePrerequisiteUnavailable(JobActionRequired):
    pass


external_failures = (
    IntegrationUnavailable,
    PipelinePrerequisiteUnavailable,
    CodexAuthenticationRequired,
    CodexConfigurationError,
    CodexModelUnavailable,
    CodexUnavailable,
    CodexUsageLimit,
)
round_failures = (
    *external_failures,
    RunnerCommandError,
    SourceFunctionUnavailable,
    SourceUnavailable,
    MediaUnavailable,
    PublicationUnavailable,
    CodexExecutionError,
    CodexOutputLimit,
    CodexTimeout,
    ValueError,
    KeyError,
    TypeError,
    OSError,
)


def external_failure(error):
    return isinstance(error, (*external_failures, PermissionError)) or (isinstance(error, MediaHttpUnavailable) and error.status in {401, 403})
