import hashlib
import stat

from app.agent_files import website_path
from app.document_download_information import check_document_download_information
from app.website_publication import PublicationUnavailable


def release_download_files(review, repository):
    documents = [entry for entry in review.get("source_downloads", []) if entry.get("kind") == "HTML_PAGE"]
    if not documents:
        return {}
    planned = review.get("function_planning", {}).get("download_files", {})
    root = repository.root / "dist" / repository.slug
    manifest = repository.validated_release["files"]
    result = {}
    for entry in documents:
        path = website_path(entry["path"])
        expected = planned.get(path)
        if not path.endswith(".html") or not isinstance(expected, dict) or set(expected) != {"sha256", "bytes"}:
            raise PublicationUnavailable("HTML-Export benötigt seine unabhängig geplante eigene Quelldatei")
        original = repository.site / path
        if original.is_symlink() or not original.is_file() or original.stat().st_size != expected["bytes"]:
            raise PublicationUnavailable("HTML-Export-Quelldatei wurde nach der unabhängigen Planung verändert")
        with original.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != expected["sha256"]:
                raise PublicationUnavailable("HTML-Export-Quellinhalt wurde nach der unabhängigen Planung verändert")
        target = root / path
        metadata = target.lstat()
        if not stat.S_ISREG(metadata.st_mode) or path not in manifest or not 0 < metadata.st_size <= 20 * 1024 * 1024:
            raise PublicationUnavailable("Gebauter HTML-Export besitzt keine begrenzte freigegebene Artefaktdatei")
        check_document_download_information(review, entry["url"], path, target.read_bytes(), manifest)
        result[path] = {"sha256": manifest[path], "bytes": metadata.st_size}
    return result
