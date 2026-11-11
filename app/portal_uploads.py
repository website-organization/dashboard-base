import hashlib
import os
import resource
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from app.media_formats import verified_media
from app.portal_video import verified_video


def pdf_text(content):
    with TemporaryDirectory(prefix="customer-pdf-") as temporary:
        source, destination = Path(temporary) / "upload.pdf", Path(temporary) / "content.txt"
        source.write_bytes(content)
        source.chmod(0o600)
        command = [sys.executable, "-m", "app.portal_uploads", str(source), str(destination)]
        try:
            result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=15, umask=0o077)
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("Die PDF konnte nicht rechtzeitig gelesen werden. Bitte eine kleinere PDF hochladen.") from None
        if result.returncode or not destination.is_file() or destination.stat().st_size > 131072:
            raise ValueError("Die PDF konnte nicht gelesen werden. Bitte eine gültige unverschlüsselte PDF hochladen.")
        text = destination.read_text(encoding="utf-8")
        return text[:32000] + ("\n[Textauszug gekürzt; vollständige Seitenbilder sind beigefügt.]" if len(text) > 32000 else "")


def uploaded_files(files):
    supplied = [value for value in files if value.filename]
    if len(supplied) > 8:
        raise ValueError("Bitte höchstens acht Dateien anhängen.")
    entries, total = [], 0
    for value in supplied:
        video = value.mimetype in {"video/mp4", "video/webm"}
        limit = (20 if video else 6) * 1024 * 1024
        content = value.stream.read(limit + 1)
        total += len(content)
        if not content or len(content) > limit or total > 32 * 1024 * 1024:
            raise ValueError("Bilder/PDFs: je 6 MB, Videos: je 20 MB, alle Anhänge zusammen: 32 MB.")
        text = None
        if video:
            mime, content = value.mimetype, verified_video(content, value.mimetype)
        elif content.startswith(b"%PDF-"):
            mime, text = "application/pdf", pdf_text(content)
        else:
            try:
                _, mime, content = verified_media(value.mimetype, content)
            except (OSError, ValueError, Warning):
                raise ValueError("Die Bilddatei konnte nicht gelesen werden. Bitte ein gültiges Bild hochladen.") from None
            if mime not in {"image/png", "image/jpeg", "image/webp", "image/gif"}:
                raise ValueError("Bitte PNG-, JPEG-, WebP-, GIF-Bilder oder PDF-Dateien verwenden.")
        filename = value.filename.replace("\\", "/").rsplit("/", 1)[-1]
        filename = "".join(character for character in filename if 32 <= ord(character) != 127)[:150] or "Datei"
        entries.append(
            {"filename": filename, "content_type": mime, "content": content, "sha256": hashlib.sha256(content).hexdigest(), "extracted_text": text}
        )
    return entries


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
    resource.setrlimit(resource.RLIMIT_FSIZE, (131072, 131072))
    arguments = ["pdftotext", "-f", "1", "-l", "20", "-enc", "UTF-8", "-nopgbrk", "-q", *sys.argv[1:]]
    os.execvp(arguments[0], arguments)
