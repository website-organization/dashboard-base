import hashlib

from app.agent_files import website_path
from app.source_download_migrations import recovered_download_valid
from app.source_download_urls import source_download_urls


def recovery_reference_links(workspace, source, downloads):
    records = [entry for entry in downloads if "recovery" in entry]
    if not records:
        return set()
    original, files, references = set(source_download_urls(source)), workspace.files(), set()
    for entry in records:
        address = entry.get("url")
        if address not in original or entry.get("kind") != "FILE" or not recovered_download_valid(entry, address):
            raise ValueError("Herkunftslink benötigt den gültigen eigenen Ersatzdownload-Vertrag")
        path = website_path(entry.get("path"), media=True)
        content = files.get(path)
        if content is None or len(content) != entry.get("bytes") or hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise ValueError("Herkunftslink benötigt die tatsächlich vorhandenen unveränderten Ersatzdokumentbytes")
        references.add(entry["recovery"]["reference_url"])
    return references
