from pathlib import PurePosixPath
from urllib.parse import urldefrag
import re

from app.agent_files import media_extensions, website_path
from app.download_filename import valid_download_filename
from app.function_contract_cache import cached_function_contracts
from app.function_contract_failure import contract_failure
from app.function_download_filename import binary_download_filename
from app.function_download_files import html_download_details
from app.function_download_protocol import requested_function_downloads
from app.source_download_migrations import recovered_download_valid
from app.source_function_inventory import inventory_digest
from app.website_limits import maximum_website_file_bytes


def source_function_downloads(review, plan, page, findings=None):
    cached = cached_function_contracts(review, plan, page, "downloads")
    if cached is not None:
        return cached
    required = requested_function_downloads(plan, page)
    if not required:
        return []
    source_sha256 = inventory_digest(review["source"])
    if review.get("source_downloads_policy") != 2 or review.get("source_downloads_source_sha256") != source_sha256:
        raise ValueError("Originaldownloads benötigen ihre vollständige aktuelle Dateivorbereitung")
    records = review.get("source_downloads", [])
    if not isinstance(records, list) or any(not isinstance(entry, dict) or not isinstance(entry.get("url"), str) for entry in records):
        raise ValueError("Originaldownloads besitzen keinen eindeutigen vorbereiteten Bestand")
    by_url = {entry["url"]: entry for entry in records}
    if len(by_url) != len(records):
        raise ValueError("Originaldownloads besitzen widersprüchliche Dateizuordnungen")
    contracts = []
    for identifier, selection in required.items():
        try:
            address = urldefrag(selection["source"].get("attributes", {}).get("href", ""))[0]
            entry = by_url.get(address)
            if not entry or entry.get("kind") not in {"FILE", "HTML_PAGE"}:
                raise ValueError("Originaldownload benötigt eine tatsächlich vorbereitete unveränderte Datei")
            if not recovered_download_valid(entry, address):
                raise ValueError("Ersatzdownload besitzt keinen gültigen belegten Korrekturvertrag")
            path = website_path(entry.get("path"), media=True)
            document = entry["kind"] == "HTML_PAGE"
            if not document and PurePosixPath(path).suffix.lower() not in media_extensions:
                raise ValueError("Originaldownload benötigt eine erlaubte binäre Mediendatei")
            details = html_download_details(review, entry, selection["source"]) if document else entry
            digest = details.get("sha256")
            if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest) or not document and entry.get("source_sha256") != digest:
                raise ValueError("Originaldownload besitzt keine unveränderte eindeutige Originalprüfsumme")
            size = details.get("bytes")
            if type(size) is not int or not 0 < size <= maximum_website_file_bytes:
                raise ValueError("Originaldownload besitzt keine begrenzte eigene Dateigröße")
            filename = (
                details.get("filename")
                if document
                else binary_download_filename(entry, selection["source"], review["source"]["pages"][page["source_page"]]["url"])
            )
            if not isinstance(filename, str) or not valid_download_filename(filename):
                raise ValueError("Originaldownload benötigt einen belegten ursprünglichen Dateinamen")
            contract = {
                "id": identifier,
                "case_id": selection["case_id"],
                "source_url": address,
                "path": path,
                "sha256": digest,
                "bytes": size,
                "filename": filename,
            }
            contracts.append({**contract, "contract_sha256": inventory_digest(contract)})
        except (ValueError, KeyError, TypeError, OSError) as error:
            contract_failure(findings, page, "downloads", identifier, error)

    return contracts
