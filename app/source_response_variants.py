from collections import defaultdict


def captured_response_variants(rows):
    groups = defaultdict(dict)
    for row in rows:
        entry = {
            "url": row.url,
            "status": "CAPTURED",
            "final_url": row.final_url,
            "sha256": row.sha256,
            "bytes": row.size,
            "content_type": row.content_type,
            "content_disposition": None,
            "provenance": "DOCUMENT_ARCHIVE",
        }
        identity = row.final_url, row.sha256, row.content_type
        prior = groups[row.url].get(identity)
        if prior and prior != entry:
            raise ValueError("Dieselbe Originalantwort besitzt widersprüchliche Herkunftsmetadaten")
        groups[row.url][identity] = entry
    result = {}
    for url, entries in groups.items():
        variants = [entry for _, entry in sorted(entries.items())]
        result[url] = {**variants[0], **({"variants": variants, "representative_only": True} if len(variants) > 1 else {})}
    return result
