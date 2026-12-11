import json
import subprocess
import sys
from pathlib import Path
from threading import Lock
from time import monotonic

from app.build_artifact_files import ArtifactOwnerMismatch, artifact_manifest

size_cache, size_cache_lock = {}, Lock()


def report_file_sizes(build_ids):
    result, roots, pending = {}, {}, set()
    now = monotonic()
    for identifier in set(build_ids):
        try:
            with artifact_manifest(identifier, create=False, snapshot=True) as (root, _):
                roots[identifier] = str(root)
            with size_cache_lock:
                cached = size_cache.get(str(root))
            if cached and now - cached[0] < 30:
                result[identifier] = cached[1]
            else:
                pending.add(str(root))
        except (FileNotFoundError, ArtifactOwnerMismatch):
            result[identifier] = 0
    if pending:
        response = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("job_report_scan.py"))],
            input=json.dumps(sorted(pending)).encode(),
            capture_output=True,
            check=True,
            timeout=10,
        )
        measured = json.loads(response.stdout)
        with size_cache_lock:
            size_cache.update({root: (monotonic(), value) for root, value in measured.items()})
            for root in sorted(size_cache, key=lambda key: size_cache[key][0])[:-128]:
                size_cache.pop(root)
        result.update({identifier: measured[root] for identifier, root in roots.items() if root in measured})
    return result
