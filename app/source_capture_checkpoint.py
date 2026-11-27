from pathlib import Path
import json
import os

from app.probe_protocol import source_result
from app.source_limits import maximum_source_output_bytes


def save_capture_checkpoint(directory, source):
    if directory is None:
        return
    root = Path(directory)
    temporary = root / "source-checkpoint.pending"
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w") as output:
        json.dump(source, output, ensure_ascii=True)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, root / "source-checkpoint.json")


def load_capture_checkpoint(directory):
    if directory is None:
        return None
    path = Path(directory) / "source-checkpoint.json"
    if not path.exists():
        return None
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum_source_output_bytes:
        raise ValueError("Ungültiger persistenter Erfassungsstand")
    source = json.loads(path.read_bytes())
    if not source_result(source):
        raise ValueError("Persistenter Erfassungsstand ist nicht strukturiert lesbar")
    return source


def checkpoint_pages(directory, pages, pending, unavailable, extra=(), findings=()):
    if not pages:
        return
    state = {"source_url": pages[0]["url"], "pages": pages, "capture_pending": list(dict.fromkeys([*extra, *pending]))}
    if unavailable:
        state["unavailable_pages"] = unavailable
    if findings:
        state["capture_findings"] = [str(finding)[:4000] for finding in findings]
    save_capture_checkpoint(directory, state)


def finish_capture(directory, pages, pending, unavailable, findings=()):
    from app.source_content import describe_source_content

    if not pages:
        raise ValueError("Keine Originalseite konnte erfasst werden")
    result = {"source_url": pages[0]["url"], "pages": pages, "capture_pending": pending}
    findings = [*findings, *(page["url"] + ": " + message for page in pages for message in page.get("capture_errors", []))]
    if findings:
        result["capture_findings"] = [message[:4000] for message in findings]
    if unavailable:
        result["unavailable_pages"] = unavailable
    result = describe_source_content(result)
    save_capture_checkpoint(directory, result)
    return result
