import hashlib


def prepared_image_entry(asset, path, content, size, decision, aliases, original_display):
    return {
        "path": path,
        "url": asset.source_url,
        "source_urls": aliases.get(asset.source_url, []),
        "width": size[0],
        "height": size[1],
        "quality": decision,
        "sha256": hashlib.sha256(content).hexdigest(),
        **({"original_display": original_display} if original_display else {}),
    }
