import hashlib
import json
import os
import re
import signal
import subprocess
import sys
from contextlib import suppress
from pathlib import Path

from app.agent_files import media_extensions
from app.download_filename import response_download_filename, valid_download_filename
from app.download_formats import verified_download
from app.media_formats import verified_media
from app.media_missing_image import missing_image_response, valid_missing_image_response
from app.source_http import SourceHttpError, fetch_public


class MediaUnavailable(RuntimeError):
    pass


class MediaHttpUnavailable(MediaUnavailable):
    def __init__(self, status):
        self.status = status
        super().__init__(f"Originalmedium antwortet mit HTTP {status}")


class MediaImageUnavailable(MediaUnavailable):
    def __init__(self, response):
        self.response = response
        super().__init__("Original-CMS meldet ein nicht verfügbares Bild")


def collect_public_media(url, timeout=35, response_filename=False):
    if not isinstance(url, str) or len(url) > 4096 or type(timeout) not in {int, float} or not 0 < timeout <= 60:
        raise MediaUnavailable("Begrenzte Medienquelle und Übernahmezeit erforderlich")
    environment = {"PATH": os.environ.get("PATH", os.defpath), "LANG": "C.UTF-8"}
    for name in ["SSL_CERT_FILE", "SSL_CERT_DIR"]:
        if os.environ.get(name):
            environment[name] = os.environ[name]
    process = subprocess.Popen(
        [sys.executable, "-m", "app.media_process"],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        request = {"url": url, **({"response_filename": True} if response_filename else {})}
        output, _ = process.communicate(json.dumps(request, ensure_ascii=True).encode(), timeout=timeout)
    except BaseException as error:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)
        if isinstance(error, subprocess.TimeoutExpired):
            raise MediaUnavailable("Medienübernahme überschreitet das Zeitlimit") from None
        raise
    if process.returncode == 2 and len(output) <= 16384:
        try:
            failure = json.loads(output)
        except (ValueError, UnicodeError):
            failure = None
        if valid_missing_image_response(failure):
            raise MediaImageUnavailable(failure)
        if (
            isinstance(failure, dict)
            and set(failure) == {"error", "status"}
            and failure["error"] == "http"
            and type(failure["status"]) is int
            and 400 <= failure["status"] <= 599
        ):
            raise MediaHttpUnavailable(failure["status"])
    if process.returncode or len(output) > 20 * 1024 * 1024 + 16384:
        raise MediaUnavailable("Medienquelle konnte nicht geprüft übernommen werden")
    header, separator, content = output.partition(b"\n")
    if not separator or len(header) > 16384 or not 0 < len(content) <= 20 * 1024 * 1024:
        raise MediaUnavailable("Medienprüfung lieferte kein begrenztes Ergebnis")
    try:
        metadata = json.loads(header)
    except (ValueError, UnicodeError):
        raise MediaUnavailable("Medienprüfung lieferte keine gültigen Metadaten") from None
    expected = {"extension", "content_type", "source_sha256", "sha256", "final_url"}
    if response_filename:
        expected.add("filename")
    if not isinstance(metadata, dict) or set(metadata) != expected or metadata["sha256"] != hashlib.sha256(content).hexdigest():
        raise MediaUnavailable("Medienprüfung lieferte widersprüchliche Dateidaten")
    if (
        not isinstance(metadata["extension"], str)
        or metadata["extension"] not in media_extensions
        or not isinstance(metadata["content_type"], str)
        or len(metadata["content_type"]) > 80
    ):
        raise MediaUnavailable("Medienprüfung lieferte ein unerlaubtes Dateiformat")
    if not isinstance(metadata["source_sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", metadata["source_sha256"]):
        raise MediaUnavailable("Medienprüfung lieferte keinen gültigen Original-Hash")
    if not isinstance(metadata["final_url"], str) or len(metadata["final_url"]) > 4096:
        raise MediaUnavailable("Medienprüfung lieferte keine begrenzte Original-Adresse")
    if response_filename and not valid_download_filename(metadata["filename"]):
        raise MediaUnavailable("Originaldownload lieferte keinen gültigen begrenzten Dateinamen")
    return metadata, content


if __name__ == "__main__":
    try:
        request = json.loads(sys.stdin.buffer.read(32768))
        response_metadata = {} if request.get("response_filename") is True else None
        options = {"response_metadata": response_metadata} if response_metadata is not None else {}
        final, content_type, content = fetch_public(request["url"], maximum_bytes=20 * 1024 * 1024, timeout=30, allow_gzip=True, **options)
        if failure := missing_image_response(final, content_type, content):
            sys.stdout.buffer.write(json.dumps(failure, ensure_ascii=True).encode())
            raise SystemExit(2)
        original = hashlib.sha256(content).hexdigest()
        extension, content_type, content = (
            verified_download(content_type, content, final) if response_metadata is not None else verified_media(content_type, content)
        )
        metadata = {
            "extension": extension,
            "content_type": content_type,
            "source_sha256": original,
            "sha256": hashlib.sha256(content).hexdigest(),
            "final_url": final,
        }
        if response_metadata is not None:
            metadata["filename"] = response_download_filename(response_metadata["content_disposition"], final, extension)
        sys.stdout.buffer.write(json.dumps(metadata, ensure_ascii=True).encode() + b"\n" + content)
    except SourceHttpError as error:
        sys.stdout.buffer.write(json.dumps({"error": "http", "status": error.status}).encode())
        raise SystemExit(2) from None
    except Exception:
        raise SystemExit(2) from None
