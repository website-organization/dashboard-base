from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from itertools import islice


@contextmanager
def parallel_media(entries, collect):
    remaining = iter(entries)
    pending = deque()
    with ThreadPoolExecutor(max_workers=4, thread_name_prefix="website-media") as executor:
        try:
            pending.extend(executor.submit(collect, entry) for entry in islice(remaining, 4))

            def results():
                while pending:
                    yield pending.popleft().result()
                    following = next(remaining, None)
                    if following is not None:
                        pending.append(executor.submit(collect, following))

            yield results()
        finally:
            for future in pending:
                future.cancel()
