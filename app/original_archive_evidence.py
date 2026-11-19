from collections import defaultdict
from urllib.parse import urldefrag

from app.source_function_inventory import inventory_digest


def position_urls(value):
    if isinstance(value, str):
        if value.startswith(("https://", "http://")) and len(value) <= 4096:
            yield urldefrag(value)[0]
    elif isinstance(value, dict):
        for child in value.values():
            yield from position_urls(child)
    elif isinstance(value, list):
        for child in value:
            yield from position_urls(child)


class ArchiveEvidence:
    def __init__(self, catalogue, review):
        self.catalogue, self.review = catalogue, review
        self.digest = inventory_digest(review["source"])
        if review["original_snapshot"].get("source_sha256") != self.digest:
            raise ValueError("Archivnachweis gehört nicht zum gesicherten eigenen Originalstand")
        self.positions = defaultdict(dict)
        for item in catalogue.items.values():
            pages = {origin["page"] for origin in item["origins"] if type(origin["page"]) is int}
            if not pages:
                continue
            for url in set(position_urls(item["source"])):
                self.positions[url][item["id"]] = sorted(pages)
        self.keys, self.responses, self.assignments, self.observed = set(), [], [], {}
        self.initial_bytes = 0
        snapshot = review["original_snapshot"]
        keys = snapshot.get("resource_keys")
        if (
            not isinstance(keys, list)
            or type(snapshot["resources"]) is not int
            or type(snapshot["bytes"]) is not int
            or len(keys) != snapshot["resources"]
            or any(not isinstance(key, str) or len(key) != 64 or any(char not in "0123456789abcdef" for char in key) for key in keys)
            or len(set(keys)) != len(keys)
        ):
            raise ValueError("Erste Originalsicherung benötigt ihre genaue Antwortzuordnung; den Originalbestand erneut sichern")
        self.initial_keys = set(keys)

    def observe(self, views):
        documents = defaultdict(set)
        for item in self.catalogue.items.values():
            if item["kind"] == "RENDERED_DOCUMENT":
                for origin in item["origins"]:
                    documents[origin["page"]].add(item["id"])
        for row in views:
            for request in row.proof["view"]["requests"]:
                if request.get("status") != "ARCHIVED":
                    continue
                references = self.observed.setdefault((urldefrag(request["url"])[0], request["sha256"]), defaultdict(set))
                for identifier in documents[row.page_index]:
                    references[identifier].add(row.page_index)

    def record(self, identifier, row):
        if row.source_sha256 != self.digest:
            raise ValueError("Archivantwort gehört zu einem anderen Originalstand")
        references = {}
        for url in [row.url, row.final_url]:
            references.update(self.positions.get(urldefrag(url)[0], {}))
            for key, pages in self.observed.get((urldefrag(url)[0], row.sha256), {}).items():
                references[key] = sorted(set(references.get(key, [])) | pages)
        self.assignments.append(
            {
                "id": identifier,
                "owner_pages": sorted({page for pages in references.values() for page in pages}),
                "source_positions_sha256": inventory_digest(references),
            }
        )
        self.keys.add(row.resource_key)
        self.responses.append({"resource_key": row.resource_key, "sha256": row.sha256, "bytes": row.size})
        if row.resource_key in self.initial_keys:
            self.initial_bytes += row.size

    def finish(self):
        snapshot = self.review["original_snapshot"]
        if not self.initial_keys <= self.keys or self.initial_bytes != snapshot["bytes"]:
            raise ValueError("Erste Originalsicherung enthält fehlende oder veränderte ursprüngliche Antworten")
        unavailable = []
        for item in self.catalogue.items.values():
            if item["kind"] == "UNAVAILABLE_DOCUMENT":
                references = self.positions.get(urldefrag(item["source"]["url"])[0], {})
                unavailable.append(
                    {
                        "id": item["id"],
                        "source": item["source"],
                        "references": [
                            {
                                "id": key,
                                "kind": self.catalogue.items[key]["kind"],
                                "owner_pages": pages,
                                "source": self.catalogue.items[key]["source"],
                            }
                            for key, pages in sorted(references.items())
                        ],
                    }
                )
        proof = {
            "policy": 1,
            "source_sha256": self.digest,
            "initial_manifest_sha256": snapshot["manifest_sha256"],
            "initial_response_count": len(self.initial_keys),
            "initial_bytes": self.initial_bytes,
            "initial_response_keys_sha256": inventory_digest(sorted(self.initial_keys)),
            "all_initial_responses_preserved": True,
            "verified_response_count": len(self.responses),
            "verified_response_bytes": sum(entry["bytes"] for entry in self.responses),
            "verified_responses_sha256": inventory_digest(self.responses),
            "verification": "Actual own SQL response bytes checked against SHA256 and byte length before recording each assignment",
            "page_assignment": "Exact source-position URL references and actual archived browser requests bound to the same response SHA256",
            "assignments": self.assignments,
            "unassigned_response_positions": [entry["id"] for entry in self.assignments if not entry["owner_pages"]],
            "unavailable_document_references": unavailable,
        }
        self.catalogue.add("ARCHIVE_INTEGRITY", proof, {"page": None, "collection": "archive", "field": "integrity"})
