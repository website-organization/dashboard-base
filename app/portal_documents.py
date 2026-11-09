import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile, mkdtemp

from app.media_formats import verified_media


def document_process(operation, source, destination=None):
    arguments = [sys.executable, "-m", "app.document_process", operation, str(source)]
    if destination is not None:
        arguments.append(str(destination))
    with TemporaryFile() as output:
        try:
            result = subprocess.run(arguments, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.DEVNULL, timeout=25, umask=0o077)
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("Die PDF konnte nicht rechtzeitig verarbeitet werden. Bitte eine kleinere PDF hochladen.") from None
        if result.returncode or output.tell() > 65536:
            raise ValueError("Die PDF konnte nicht gelesen werden. Bitte eine gültige unverschlüsselte PDF hochladen.")
        output.seek(0)
        return output.read().decode("utf-8", errors="replace")


def document_page_count(source):
    information = document_process("info", source)
    pages = re.search(r"^Pages:\s+([0-9]+)\s*$", information, re.MULTILINE)
    unencrypted = re.search(r"^Encrypted:\s+no\s*$", information, re.MULTILINE)
    if not pages or not unencrypted or not 1 <= int(pages[1]) <= 20:
        raise ValueError("Bitte unverschlüsselte PDFs mit insgesamt höchstens 20 Seiten je Auftrag verwenden.")
    return int(pages[1])


def validate_document_pages(uploads):
    total = 0
    with TemporaryDirectory(prefix="portal-document-check-") as temporary:
        source = Path(temporary) / "upload.pdf"
        for entry in uploads:
            if entry["content_type"] == "application/pdf":
                source.write_bytes(entry["content"])
                source.chmod(0o600)
                total += document_page_count(source)
                if total > 20:
                    raise ValueError("PDF-Anhänge dürfen zusammen höchstens 20 Seiten je Auftrag enthalten.")


def document_images(source, workspace, remaining):
    count = document_page_count(source)
    if count > remaining:
        raise ValueError("PDF-Anhänge dürfen zusammen höchstens 20 Seiten enthalten.")
    directory = Path(mkdtemp(prefix="document-vision-", dir=workspace))
    document_process("render", source, directory / "page")
    pages = sorted(directory.iterdir(), key=lambda path: int(path.stem.split("-")[-1]))
    if len(pages) != count or any(not re.fullmatch(r"page-[0-9]+\.jpg", page.name) or page.is_symlink() for page in pages):
        raise ValueError("Die PDF konnte nicht vollständig als Seitenbilder gelesen werden.")
    for page in pages:
        if not page.is_file() or page.stat().st_size > 4 * 1024 * 1024 or page.stat().st_mode & 0o077:
            raise ValueError("Die PDF-Seitenbilder überschreiten die erlaubten Grenzen.")
        _, mime, _ = verified_media("image/jpeg", page.read_bytes())
        if mime != "image/jpeg" or page.stat().st_uid != os.geteuid():
            raise ValueError("Die PDF-Seitenbilder sind ungültig.")
    return pages
