from contextlib import contextmanager

from sqlalchemy import text

from app.database import database
from app.job_action_required import JobActionRequired
from app.job_deferred import JobDeferred


class PaymentDataError(JobActionRequired):
    pass


class PaymentBusy(JobDeferred):
    def __init__(self):
        super().__init__("PAYMENT_BUSY", 15)


@contextmanager
def payment_lock():
    with database.engine.connect() as connection:
        acquired = connection.scalar(text("SELECT pg_try_advisory_lock(805124, 1)"))
        connection.commit()
        if not acquired:
            raise PaymentBusy()
        try:
            yield
        finally:
            try:
                connection.execute(text("SELECT pg_advisory_unlock(805124, 1)"))
                connection.commit()
            except Exception:
                connection.invalidate()
                raise
