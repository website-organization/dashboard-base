import hashlib
import re

from app.media_process import MediaHttpUnavailable, MediaUnavailable, collect_public_media
from app.source_http import fetch_public
from app.source_reference_links import SourceReferenceLinks

document_migrations = {
    "http://www.pknds.de/fileadmin/user_upload/Dokumente/Rechtliches/Sozialrechtliches/zulassungsverordnungneu.pdf": {
        "evidence_url": "https://www.pknds.de/kammer/rechtliches/gesetzliche-grundlagen/",
        "reference_url": "https://www.gesetze-im-internet.de/zo-_rzte/BJNR005720957.html",
        "reference_title": "Zulassungsverordnung für Vertragsärzte (Ärzte-ZV)",
        "target_url": "https://www.gesetze-im-internet.de/zo-_rzte/Ärzte-ZV.pdf",
        "target_sha256": "245c6493c032440d2d5725f668ba8c13c23356309bbdc72f2372aa681ca6ded7",
    }
}


def recovered_download_valid(record, url):
    if "recovery" not in record:
        return True
    recovery, migration = record["recovery"], document_migrations.get(url)
    if not migration or not isinstance(recovery, dict):
        return False
    expected = {"policy", "original_status", "original_url", "evidence_sha256", *migration}
    return (
        set(recovery) == expected
        and type(recovery.get("policy")) is int
        and recovery["policy"] == 1
        and type(recovery.get("original_status")) is int
        and recovery["original_status"] in {404, 410}
        and recovery.get("original_url") == url
        and all(recovery.get(key) == value for key, value in migration.items())
        and isinstance(recovery.get("evidence_sha256"), str)
        and re.fullmatch(r"[a-f0-9]{64}", recovery["evidence_sha256"]) is not None
        and record.get("final_url") == migration["target_url"]
        and record.get("source_sha256") == record.get("sha256") == migration["target_sha256"]
        and record.get("content_type") == "application/pdf"
    )


def recover_source_download(url, error):
    migration = document_migrations.get(url)
    if not isinstance(error, MediaHttpUnavailable) or error.status not in {404, 410} or migration is None:
        raise error
    final, _, content = fetch_public(migration["evidence_url"], maximum_bytes=1048576, timeout=20, allow_gzip=True, html_only=True)
    if final != migration["evidence_url"]:
        raise MediaUnavailable("Belegte Download-Korrektur besitzt keinen aktuellen eindeutigen Herausgeberverweis")
    parser = SourceReferenceLinks(final)
    parser.feed(content.decode("utf-8", errors="strict"))
    parser.close()
    if not any(link["url"] == migration["reference_url"] and " ".join(link["text"].split()) == migration["reference_title"] for link in parser.links):
        raise MediaUnavailable("Herausgeber bestätigt das Ersatzdokument nicht mehr")
    metadata, content_bytes = collect_public_media(migration["target_url"], timeout=50, response_filename=True)
    recovery = {"policy": 1, "original_url": url, "original_status": error.status, "evidence_sha256": hashlib.sha256(content).hexdigest()}
    metadata = {**metadata, "recovery": {**recovery, **migration}}
    if not recovered_download_valid(metadata, url) or hashlib.sha256(content_bytes).hexdigest() != migration["target_sha256"]:
        raise MediaUnavailable("Ersatzdownload weicht vom belegten geprüften Dokument ab")
    return metadata, content_bytes
