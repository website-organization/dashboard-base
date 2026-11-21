import re
from io import BytesIO
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from PIL import Image

from app.source_cms_variants import cms_variant_family


def named_image_key(asset):
    if asset.content_type not in {"image/png", "image/jpeg", "image/webp", "image/avif"}:
        return None
    if family := cms_variant_family(asset.source_url):
        return family
    parsed = urlsplit(asset.source_url)
    name = PurePosixPath(parsed.path)
    if parsed.query or parsed.fragment or name.suffix.casefold() not in {".png", ".jpg", ".jpeg", ".webp", ".avif"}:
        return None
    stem = re.sub(r"^[0-9]{1,4}_", "", name.stem.casefold())
    if not stem:
        return None
    return parsed.scheme, parsed.netloc.casefold(), stem


def named_image_groups(assets, cms_candidates=()):
    groups = {}
    for asset in assets:
        key = named_image_key(asset)
        if key is not None:
            groups.setdefault(key, []).append(asset)
    return [
        group for key, group in groups.items() if len(group) > 1 and (len(key) != 4 or any(asset.source_url in cms_candidates for asset in group))
    ]


def larger_image_candidate(original, candidate, dimensions):
    first, second = dimensions.get(original.source_url), dimensions.get(candidate.source_url)
    if first is None or second is None:
        return False
    return all(larger >= smaller * 1.2 for smaller, larger in zip(first, second, strict=True)) and (
        0.98 <= second[0] / second[1] / (first[0] / first[1]) <= 1.02
    )


def named_image_dimensions(assets, cms_candidates=()):
    dimensions = {}
    for group in named_image_groups(assets, cms_candidates):
        for asset in group:
            with Image.open(BytesIO(asset.content)) as image:
                if getattr(image, "n_frames", 1) == 1:
                    dimensions[asset.source_url] = image.size
    return dimensions
