from contextlib import contextmanager
from contextvars import ContextVar

assessment_phase_context = ContextVar("assessment_phase_context", default=None)


@contextmanager
def phase_assessments(context):
    token = assessment_phase_context.set(context)
    try:
        yield
    finally:
        assessment_phase_context.reset(token)


def contextual_assessment(prompt):
    context = assessment_phase_context.get()
    return {**prompt, "current_phase_context": context} if context is not None else prompt
