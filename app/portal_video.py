import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile
from threading import BoundedSemaphore

video_slot = BoundedSemaphore(1)


def video_operation(operation, path):
    with TemporaryFile() as output:
        try:
            result = subprocess.run(
                [sys.executable, "-m", "app.video_process", operation, str(path)],
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.DEVNULL,
                timeout=12,
                umask=0o077,
            )
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("Das Video konnte nicht rechtzeitig geprüft werden. Bitte eine kleinere MP4- oder WebM-Datei verwenden.") from None
        if result.returncode or output.tell() > 65536:
            raise ValueError("Das Video ist beschädigt oder konnte nicht gelesen werden. Bitte eine gültige MP4- oder WebM-Datei verwenden.")
        output.seek(0)
        return output.read()


def verified_video(content, mime):
    if mime not in {"video/mp4", "video/webm"}:
        raise ValueError("Bitte MP4- oder WebM-Videos verwenden.")
    if not video_slot.acquire(timeout=1):
        raise ValueError("Es wird gerade ein Video geprüft. Bitte senden Sie Ihren Auftrag gleich erneut.")
    try:
        return checked_video(content, mime)
    finally:
        video_slot.release()


def checked_video(content, mime):
    with TemporaryDirectory(prefix="portal-video-") as temporary:
        source = Path(temporary) / ("upload.mp4" if mime == "video/mp4" else "upload.webm")
        source.write_bytes(content)
        source.chmod(0o600)
        try:
            information = json.loads(video_operation("probe", source))
        except (ValueError, UnicodeError):
            raise ValueError("Das Video konnte nicht gelesen werden. Bitte eine gültige MP4- oder WebM-Datei verwenden.") from None
        formats = information.get("format", {}).get("format_name", "").split(",")
        expected = "mp4" if mime == "video/mp4" else "webm"
        videos = [stream for stream in information.get("streams", []) if stream.get("codec_type") == "video"]
        if (
            expected not in formats
            or not videos
            or any(type(stream.get(name)) is not int or not 1 <= stream[name] <= 4096 for stream in videos for name in ["width", "height"])
        ):
            raise ValueError("Bitte ein MP4- oder WebM-Video mit Bildspur und höchstens 4096 Pixeln je Bildkante verwenden.")
        video_operation("decode", source)
    return content
