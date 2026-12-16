from contextlib import contextmanager
from pathlib import Path
from threading import BoundedSemaphore

from app.job_process import check_process_job


def validation_capacity():
    limits = []
    for name in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            value = (Path(name)).read_text().strip()
            if value != "max":
                limits.append(int(value))
        except (OSError, ValueError):
            continue
    if not limits:
        return 4
    gibibyte = 1024**3
    return max(1, min(4, (min(limits) - 2 * gibibyte) // gibibyte))


validation_slots = BoundedSemaphore(validation_capacity())


@contextmanager
def validation_slot():
    while not validation_slots.acquire(timeout=0.25):
        check_process_job(cached=True)
    try:
        check_process_job()
        yield
    finally:
        validation_slots.release()
