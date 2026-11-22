import time
from urllib.parse import urldefrag

from app.source_http import SourceUnavailable, fetch_public
from app.source_umap_assets import collect_umap_assets
from app.source_umap_backup import umap_backup_address, umap_backup_record
from app.source_umap_document import umap_configuration, umap_identity, umap_layer, umap_layer_addresses


def umap_controls(page):
    return [
        (index, element["attributes"].get("src", ""))
        for index, element in enumerate(page.get("interactive_elements", []))
        if element.get("tag") == "iframe" and umap_identity(element.get("attributes", {}).get("src")) is not None
    ]


def collect_umap(page, deadline, cache):
    controls = umap_controls(page)
    if not controls:
        return
    if len(controls) > 8:
        raise SourceUnavailable("Originalseite enthält zu viele eingebettete uMap-Karten")

    def read(url):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise SourceUnavailable("Ursprüngliche eingebettete Karte konnte nicht vollständig innerhalb der Einlesezeit erfasst werden")
        try:
            final, _, content = fetch_public(url, maximum_bytes=4 * 1024 * 1024, timeout=min(20, remaining), allow_gzip=True)
        except SourceUnavailable as error:
            raise SourceUnavailable("Ursprüngliche Kartenquelle nicht vollständig abrufbar: " + url + "; " + str(error)) from error
        if final != url:
            raise SourceUnavailable("Ursprüngliche eingebettete Karte wurde auf einen anderen Dokumentstand umgeleitet")
        return content

    maps = []
    try:
        for control, frame_url in controls:
            url = urldefrag(frame_url)[0]
            if url not in cache:
                value = umap_configuration(url, read(url))
                layers = []
                for layer in umap_layer_addresses(value["configuration"]):
                    if layer["url"] not in cache:
                        cache[layer["url"]] = {**layer, **umap_layer(read(layer["url"]))}
                    layers.append(cache[layer["url"]])
                cache[url] = {**value, "layers": layers}
            entry = {"control": control, "frame_url": frame_url, **cache[url]}
            if address := umap_backup_address(entry):
                if address not in cache:
                    cache[address] = read(address)
                entry["backup"] = umap_backup_record(entry, cache[address])
            maps.append(entry)
        page["embedded_maps"] = maps
        collect_umap_assets(page)
    except (ValueError, KeyError, TypeError, UnicodeError, RecursionError) as error:
        raise SourceUnavailable("Ursprüngliche eingebettete Karte benötigt eine vollständige Erfassung: " + str(error)) from error
