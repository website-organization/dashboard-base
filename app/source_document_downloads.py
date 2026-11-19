import hashlib
import re

from app.download_filename import response_download_filename, valid_download_filename
from app.media_process import MediaUnavailable
from app.source_http import fetch_public


def prepared_document_download(record, url, routes):
    if url not in routes:
        return False
    return (
        isinstance(record, dict)
        and record.get("kind") == "HTML_PAGE"
        and type(record.get("html_policy")) is int
        and record["html_policy"] == 1
        and record.get("url") == url
        and record.get("path") == routes[url]
        and record.get("content_type") == "text/html"
        and isinstance(record.get("final_url"), str)
        and routes.get(record["final_url"]) == routes[url]
        and type(record.get("bytes")) is int
        and 0 < record["bytes"] <= 1048576
        and isinstance(record.get("source_sha256"), str)
        and re.fullmatch(r"[a-f0-9]{64}", record["source_sha256"]) is not None
        and "filename" in record
        and valid_download_filename(record["filename"])
    )


def prepare_document_downloads(progress, requested, routes, records):
    result = []
    for url in requested:
        if url not in routes:
            continue
        progress.verify()
        record = records.get(url)
        if not prepared_document_download(record, url, routes):
            headers = {}
            final, content_type, content = fetch_public(
                url, maximum_bytes=1048576, timeout=30, allow_gzip=True, html_only=True, response_metadata=headers
            )
            if content_type.partition(";")[0].strip().lower() != "text/html" or not content or routes.get(final) != routes[url]:
                raise MediaUnavailable("Originaler HTML-Download gehört nicht mehr zum vollständig erfassten Dokument")
            record = {
                "kind": "HTML_PAGE",
                "html_policy": 1,
                "url": url,
                "path": routes[url],
                "final_url": final,
                "content_type": "text/html",
                "source_sha256": hashlib.sha256(content).hexdigest(),
                "bytes": len(content),
                "filename": response_download_filename(headers.get("content_disposition", "")),
            }
        result.append(record)
    return result
