import logging
import threading
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

logger = logging.getLogger(__name__)
maximum_parallel_jobs = 10


def run_job_pool(application, process, schedule, concurrency=maximum_parallel_jobs):
    def available_job():
        try:
            processed = process(application)
        except Exception as error:
            logger.error("Worker nicht verfügbar: %s", type(error).__name__)
            processed = False
        if not processed:
            threading.Event().wait(2)
        return processed

    with ThreadPoolExecutor(max_workers=concurrency, thread_name_prefix="persistent-job") as executor:
        active = set()
        while True:
            schedule()
            for future in tuple(active):
                if future.done():
                    active.remove(future)
                    future.result()
            active.update(executor.submit(available_job) for _ in range(concurrency - len(active)))
            wait(active, timeout=2, return_when=FIRST_COMPLETED)
