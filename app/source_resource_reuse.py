from urllib.parse import urlsplit

from app.build_artifact_records import artifact_records, save_artifact_records

static_extensions = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".svg", ".css", ".js", ".woff", ".woff2", ".ttf", ".ico")


def reuse_static_original_resources(build_id, digest, index):
    urls = {
        entry["url"]
        for entry in index
        if urlsplit(entry["url"]).path.lower().endswith(static_extensions) and not any("document" in group for group in entry["references"].values())
    }
    if not urls:
        return
    rows = artifact_records("resources", build_id, url=urls)
    existing = {row.url for row in rows if row.source_sha256 == digest}
    candidates, ambiguous = {}, set()
    for row in rows:
        previous = candidates.setdefault(row.url, row)
        if (previous.sha256, previous.content_type, previous.final_url) != (row.sha256, row.content_type, row.final_url):
            ambiguous.add(row.url)
    pending = []
    for url, row in candidates.items():
        if url in existing or url in ambiguous:
            continue
        values = {name: getattr(row, name) for name in ("resource_key", "url", "final_url", "content_type", "sha256", "size")}
        pending.append({**values, "source_sha256": digest, "_files": dict(row._files)})
    if pending:
        save_artifact_records("resources", build_id, pending)
