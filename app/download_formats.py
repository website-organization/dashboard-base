import re
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from app.media_formats import verified_media

file_types = {
    ".zip": "application/zip",
    ".doc": "application/msword",
    ".xls": "application/vnd.ms-excel",
    ".ppt": "application/vnd.ms-powerpoint",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".odt": "application/vnd.oasis.opendocument.text",
    ".ods": "application/vnd.oasis.opendocument.spreadsheet",
    ".odp": "application/vnd.oasis.opendocument.presentation",
    ".rtf": "application/rtf",
    ".csv": "text/csv",
}


def verified_download(content_type, content, url):
    if not content or len(content) > 20 * 1024 * 1024:
        raise ValueError("Download ist leer oder überschreitet die Dateigrenze")
    mime = content_type.partition(";")[0].strip().lower()
    header = content[:4096].decode("utf-8-sig", errors="replace")
    feed = re.match(r"\s*(?:<\?xml[^>]*>\s*)?(?:<!--.*?-->\s*)*<(?:[\w.-]+:)?(rss|feed|RDF)(?:\s|>)", header, re.DOTALL)
    if feed and feed[1] == "RDF" and "http://purl.org/rss/1.0/" not in header:
        feed = None
    if feed:
        return ".xml", "application/atom+xml" if feed[1] == "feed" else "application/rss+xml", content
    extension = PurePosixPath(urlsplit(url).path).suffix.lower()
    matches = [suffix for suffix, kind in file_types.items() if kind == mime]
    if mime == "application/octet-stream" and extension in file_types:
        matches = [extension]
    if matches:
        selected = extension if extension in matches else matches[0]
        if selected in {".zip", ".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"} and not content.startswith(b"PK"):
            raise ValueError("Originaler Dokumenttyp widerspricht seinen Downloadbytes")
        if selected in {".doc", ".xls", ".ppt"} and not content.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
            raise ValueError("Originaler Dokumenttyp widerspricht seinen Downloadbytes")
        if selected == ".rtf" and not content.lstrip().startswith(b"{\\rtf"):
            raise ValueError("Originaler Dokumenttyp widerspricht seinen Downloadbytes")
        if selected == ".csv":
            content.decode("utf-8-sig")
        return selected, file_types[selected], content
    if mime == "application/octet-stream" and not content.startswith(b"%PDF-"):
        return ".bin", mime, content
    try:
        extension, kind, verified = verified_media(content_type, content)
        return (extension, kind, content) if verified == content else (".bin", "application/octet-stream", content)
    except (ValueError, OSError):
        if mime.startswith("image/") or mime == "application/pdf":
            raise
        return ".bin", "application/octet-stream", content
