from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import suppress
from pathlib import Path
import hashlib
import json
import os
import signal
import subprocess
import sys

from app.resource_capture_checkpoint import partial_resource_checkpoint, save_resource_checkpoint
from app.source_capture_archive import configure_source_capture, private_capture_directory
from app.source_http import SourceHttpError, SourceUnavailable, fetch_public


def resource_result(value, urls):
    if not isinstance(value, dict) or set(value) != {"version", "resources"} or type(value["version"]) is not int or value["version"] != 1:
        return False
    entries = value["resources"]
    if not isinstance(entries, list) or len(entries) != len(urls):
        return False
    recorded = set()
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("url"), str) or entry["url"] not in urls or entry["url"] in recorded:
            return False
        recorded.add(entry["url"])
        if entry.get("status") == "CAPTURED":
            if set(entry) != {"url", "status", "final_url", "sha256", "bytes", "content_type", "content_disposition"}:
                return False
            if any(
                not isinstance(entry[key], str) or len(entry[key]) > limit
                for key, limit in [("final_url", 4096), ("content_type", 256), ("content_disposition", 4096)]
            ):
                return False
            if not isinstance(entry["sha256"], str) or len(entry["sha256"]) != 64 or any(c not in "0123456789abcdef" for c in entry["sha256"]):
                return False
            if type(entry["bytes"]) is not int or not 0 <= entry["bytes"] <= 20 * 1024 * 1024:
                return False
        elif entry.get("status") == "UNAVAILABLE":
            if (
                set(entry) != {"url", "status", "http_status", "reason"}
                or not isinstance(entry["reason"], str)
                or not 1 <= len(entry["reason"]) <= 1000
            ):
                return False
            status = entry["http_status"]
            if status is not None and (type(status) is not int or not 100 <= status <= 599):
                return False
        else:
            return False
    return recorded == set(urls)


def collect_public_resources(urls, archive_directory, timeout=115):
    if not isinstance(urls, list) or not 1 <= len(urls) <= 32 or any(not isinstance(url, str) or not 1 <= len(url) <= 4096 for url in urls):
        raise SourceUnavailable("Originaldateien benötigen eine begrenzte Liste eigener Quelladressen")
    if len(set(urls)) != len(urls) or type(timeout) not in {int, float} or not 0 < timeout <= 120:
        raise SourceUnavailable("Originaldateien benötigen eindeutige Quelladressen und eine begrenzte Einlesezeit")
    environment = {"PATH": os.environ.get("PATH", os.defpath), "LANG": "C.UTF-8"}
    for name in ["SSL_CERT_FILE", "SSL_CERT_DIR"]:
        if os.environ.get(name):
            environment[name] = os.environ[name]
    request = {"urls": urls, "archive_directory": str(private_capture_directory(archive_directory))}
    process = subprocess.Popen(
        [sys.executable, "-m", "app.source_resource_process"],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        content, _ = process.communicate(json.dumps(request, ensure_ascii=True).encode(), timeout=timeout)
    except BaseException as error:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)
        if isinstance(error, subprocess.TimeoutExpired):
            partial = partial_resource_checkpoint(archive_directory, urls)
            if partial and resource_result(partial, urls):
                return partial["resources"]
            raise SourceUnavailable("Originaldateisicherung überschreitet ihr Zeitlimit") from None
        raise
    if process.returncode or len(content) > 1048576:
        if partial := partial_resource_checkpoint(archive_directory, urls):
            if resource_result(partial, urls):
                return partial["resources"]
        raise SourceUnavailable("Originaldateien konnten nicht vollständig gesichert werden")
    try:
        result = json.loads(content)
    except (ValueError, UnicodeError):
        raise SourceUnavailable("Originaldateisicherung lieferte kein gültiges Ergebnis") from None
    if not resource_result(result, urls):
        raise SourceUnavailable("Originaldateisicherung besitzt fehlende oder widersprüchliche Herkunftsdaten")
    return result["resources"]


def capture_original_resource(url):
    try:
        metadata = {}
        final, kind, content = fetch_public(url, maximum_bytes=20 * 1024 * 1024, timeout=20, allow_gzip=True, response_metadata=metadata)
        return {
            "url": url,
            "status": "CAPTURED",
            "final_url": final,
            "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
            "content_type": kind,
            "content_disposition": metadata.get("content_disposition", ""),
        }
    except SourceUnavailable as error:
        return {
            "url": url,
            "status": "UNAVAILABLE",
            "http_status": error.status if isinstance(error, SourceHttpError) else None,
            "reason": str(error)[:1000],
        }


if __name__ == "__main__":
    try:
        content = sys.stdin.buffer.read(1048577)
        if len(content) > 1048576:
            raise ValueError("Originaldateiauftrag ist zu groß")
        request = json.loads(content)
        urls = request["urls"]
        if not isinstance(urls, list) or not 1 <= len(urls) <= 32 or any(not isinstance(url, str) or not 1 <= len(url) <= 4096 for url in urls):
            raise ValueError("Originaldateiauftrag ist unvollständig")
        configure_source_capture(request["archive_directory"])
        result = []
        with ThreadPoolExecutor(max_workers=4) as executor:
            pending = [executor.submit(capture_original_resource, url) for url in urls]
            for future in as_completed(pending):
                result.append(future.result())
                save_resource_checkpoint(request["archive_directory"], result)
        sys.stdout.write(json.dumps({"version": 1, "resources": result}, ensure_ascii=True))
    except (ValueError, KeyError, TypeError, SourceUnavailable):
        raise SystemExit(2) from None
