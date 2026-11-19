from urllib.parse import urldefrag

from app.source_capture_archive import capture_count_limit
from app.source_download_urls import source_download_urls
from app.source_function_inventory import inventory_digest


def original_resource_index(source):
    resources = {}
    for index, page in enumerate(source["pages"]):
        positions = [("document", position, url) for position, url in enumerate(dict.fromkeys([page["url"], *page.get("aliases", [])]))]
        positions.extend(("media", position, entry["url"]) for position, entry in enumerate(page.get("media", [])))
        positions.extend(("script", position, entry["url"]) for position, entry in enumerate(page.get("scripts", [])) if entry.get("url"))
        positions.extend(
            ("catalog", {"state": state["id"], "position": position}, entry["url"])
            for state in page.get("catalog_states", [])
            for position, entry in enumerate(state["media"])
        )
        positions.extend(("download", position, url) for position, url in enumerate(source_download_urls({"pages": [page]})))
        for kind, position, address in positions:
            if not isinstance(address, str) or not 1 <= len(address) <= 4096:
                raise ValueError("Originaldatei besitzt keine begrenzte erfasste Quelladresse")
            url = urldefrag(address)[0]
            resource = resources.setdefault(url, {"id": "resource-" + inventory_digest({"url": url}), "url": url, "references": {}})
            group = resource["references"].setdefault(str(index), {})
            group.setdefault(kind, []).append(position)
            if len(resources) > capture_count_limit:
                raise ValueError("Originaldateiverzeichnis überschreitet seine begrenzte Ressourcenmenge")
    return [resources[url] for url in sorted(resources)]
