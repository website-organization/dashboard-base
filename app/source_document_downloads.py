import hashlib
import re

from app.download_filename import response_download_filename, valid_download_filename
from app.media_process import MediaUnavailable
from app.pipeline_check_collection import collect_check, require_no_findings
from app.source_download_archive import archived_original_response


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


def prepare_document_downloads(progress, requested, routes, records, findings=None):
    result = []
    issues = [] if findings is None else findings

    def prepare(url):
        progress.verify()
        record = records.get(url)
        if not prepared_document_download(record, url, routes):
            row = archived_original_response(progress, url)
            if row is None:
                raise MediaUnavailable("Originaler HTML-Download fehlt im gesicherten Erfassungsbestand")
            final, content_type, content = row.final_url, row.content_type, row.content
            disposition = progress.state.get("original_snapshot", {}).get("content_dispositions", {}).get(row.resource_key, "")
            headers = progress.state.get("original_resources", {}).get("responses", {}).get(url, {})
            if headers.get("sha256") == row.sha256:
                disposition = headers.get("content_disposition") or disposition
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
                "filename": response_download_filename(disposition),
            }
        result.append(record)

    for url in requested:
        if url in routes:
            collect_check("document_download", url, lambda url=url: prepare(url), issues)
    if findings is None:
        require_no_findings("document_downloads", issues)
    return result
