from contextlib import contextmanager
from copy import deepcopy
from datetime import UTC, datetime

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
from app.media_process import MediaUnavailable
from app.source_errors import SourceUnavailable

provider_failures = (
    CodexAuthenticationRequired,
    CodexConfigurationError,
    CodexExecutionError,
    CodexModelUnavailable,
    CodexOutputLimit,
    CodexTimeout,
    CodexUnavailable,
    CodexUsageLimit,
    MediaUnavailable,
    SourceUnavailable,
)


def blocked_pipeline(review, error):
    pipeline = deepcopy(review.get("pipeline", {}))
    reason = type(error).__name__ + ": " + str(error)[:4000]
    pipeline.update(status="BLOCKED", blocked_reason=reason)
    rounds = pipeline.get("rounds", [])
    phase = rounds[-1].get("phases", {}).get(str(pipeline.get("phase"))) if rounds else None
    if phase:
        phase.update(status="BLOCKED", finished_at=datetime.now(UTC).isoformat())
    return pipeline


@contextmanager
def pipeline_provider_guard(progress):
    try:
        yield
    except provider_failures as error:
        if "pipeline" not in progress.state:
            raise
        pipeline = blocked_pipeline(progress.state, error)
        progress.save("ACCEPTANCE_BLOCKED", pipeline=pipeline)
        raise JobActionRequired(pipeline["blocked_reason"]) from error
