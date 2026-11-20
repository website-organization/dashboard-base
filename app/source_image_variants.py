from pathlib import PurePosixPath
from urllib.parse import urlsplit

from app.agent_media import media_endpoint
from app.image_quality_cache import image_dimensions
from app.source_image_locations import image_variant_key


def source_image_visibility(source):
    hidden = {}
    for page in source["pages"]:
        for item in page.get("media", []):
            hidden[item["url"]] = hidden.get(item["url"], True) and item.get("initially_hidden") is True
    return hidden


def linked_source_images(source, originals):
    endpoints = {media_endpoint(address) for address in originals}
    return [
        link["url"]
        for page in source["pages"]
        for link in page.get("links", [])
        if PurePosixPath(urlsplit(link["url"]).path).suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".svg", ".svgz"}
        or media_endpoint(link["url"]) in endpoints
    ]


def preferred_source_images(assets, measured_originals=()):
    groups, retained, aliases = {}, [], {}
    for asset in assets:
        key = image_variant_key(asset.source_url)
        if isinstance(key, str) or asset.content_type not in {"image/png", "image/jpeg", "image/webp", "image/avif"}:
            retained.append(asset)
        else:
            groups.setdefault(key, []).append(asset)
    for group in groups.values():
        if any(asset.source_url in measured_originals for asset in group):
            retained.extend(group)
            continue
        dimensions = {asset.source_url: image_dimensions(asset.content) for asset in group}
        first = dimensions[group[0].source_url]
        compatible = [
            asset
            for asset in group
            if asset.content_type == group[0].content_type
            and 0.98 <= dimensions[asset.source_url][0] / dimensions[asset.source_url][1] / (first[0] / first[1]) <= 1.02
        ]
        selected = max(compatible, key=lambda asset: dimensions[asset.source_url][0] * dimensions[asset.source_url][1])
        retained.append(selected)
        aliases[selected.source_url] = [asset.source_url for asset in compatible if asset is not selected]
        retained.extend(asset for asset in group if asset not in compatible)
    return retained, aliases
