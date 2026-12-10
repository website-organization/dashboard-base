import json
import os
import signal
import subprocess
import sys
from contextlib import suppress
from pathlib import Path

from app.probe_protocol import source_result
from app.source_capture_archive import configure_source_capture, private_capture_directory
from app.source_capture_checkpoint import load_capture_checkpoint
from app.source_crawl import collect_source
from app.source_http import SourceUnavailable
from app.source_limits import maximum_source_output_bytes
from app.source_single_page import collect_single_page, single_page_result


def collect_public_source(url, timeout=None, archive_directory=None, single_page=False):
    if not isinstance(url, str) or len(url) > 4096:
        raise SourceUnavailable("Begrenzte Website-Quelle und Einlesezeit erforderlich")
    if timeout is not None and (type(timeout) not in {int, float} or not 0 < timeout <= 120):
        raise SourceUnavailable("Begrenzte Website-Quelle und Einlesezeit erforderlich")
    environment = {"PATH": os.environ.get("PATH", os.defpath), "LANG": "C.UTF-8"}
    for name in ["SSL_CERT_FILE", "SSL_CERT_DIR"]:
        if os.environ.get(name):
            environment[name] = os.environ[name]
    process = subprocess.Popen(
        [sys.executable, "-m", "app.source_process"],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        request = {"url": url}
        if single_page:
            request["single_page"] = True
        if archive_directory is not None:
            request["archive_directory"] = str(private_capture_directory(archive_directory))
        output, _ = process.communicate(json.dumps(request, ensure_ascii=True).encode(), timeout=timeout)
    except BaseException as error:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)
        if isinstance(error, subprocess.TimeoutExpired):
            partial = load_capture_checkpoint(archive_directory)
            if partial:
                return partial
            raise SourceUnavailable("Gesamtes Einlesen der Website überschreitet das Zeitlimit") from None
        raise
    if process.returncode or len(output) > maximum_source_output_bytes:
        partial = load_capture_checkpoint(archive_directory)
        if partial:
            return partial
        raise SourceUnavailable("Website-Quelle konnte nicht vollständig eingelesen werden")
    try:
        result = json.loads(output)
    except (ValueError, UnicodeError):
        raise SourceUnavailable("Website-Einlesen lieferte kein gültiges Ergebnis") from None
    if not source_result(result) and not (single_page and single_page_result(result)):
        raise SourceUnavailable("Website-Einlesen lieferte keine vollständigen Seiten")
    return result


if __name__ == "__main__":
    try:
        request = json.loads(sys.stdin.buffer.read(32768))
        if request.get("archive_directory"):
            configure_source_capture(request["archive_directory"])
        directory = request.get("archive_directory")
        previous = load_capture_checkpoint(directory)
        result = (
            collect_single_page(request["url"])
            if request.get("single_page")
            else collect_source(request["url"], parallel=True, previous=previous, archive_directory=directory)
        )
        sys.stdout.write(json.dumps(result, ensure_ascii=True))
    except (SourceUnavailable, ValueError, KeyError, TypeError):
        raise SystemExit(2) from None
