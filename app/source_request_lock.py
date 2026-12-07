import threading
from functools import wraps
from urllib.parse import urldefrag

from app import source_capture_archive

request_locks, missing_responses, request_guard = {}, {}, threading.Lock()


def serialized_capture_request(function):
    @wraps(function)
    def fetch(*arguments, **keywords):
        catalog = keywords.get("catalog_request", arguments[7] if len(arguments) > 7 else None)
        if source_capture_archive.capture is None or catalog is not None:
            return function(*arguments, **keywords)
        address = urldefrag(arguments[0] if arguments else keywords["url"])[0]
        with request_guard:
            lock = request_locks.setdefault(address, threading.RLock())
        with lock:
            if address in missing_responses:
                error_type, status = missing_responses[address]
                raise error_type(status)
            try:
                return function(*arguments, **keywords)
            except Exception as error:
                if getattr(error, "status", None) in {404, 410}:
                    missing_responses[address] = type(error), error.status
                raise

    return fetch
