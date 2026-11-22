from io import BytesIO
from pathlib import PurePosixPath
from urllib.parse import urldefrag, urlsplit

from PIL import Image

from app.media_formats import verified_image
from app.media_pdf import verified_pdf
from app.source_function_inventory import inventory_digest


def booklet_media_types(documents):
    types = {}
    for document in documents:
        for url in document.get("page_image_candidates", []):
            types.setdefault(url, set()).add("image")
        for action in document.get("actions", []):
            for target in action["targets"]:
                url = urldefrag(target)[0]
                parts = urlsplit(url)
                if parts.scheme not in {"http", "https"}:
                    continue
                if action["kind"] == "TAnnoActionPhotoSlide":
                    types.setdefault(url, set()).add("image")
                elif PurePosixPath(parts.path).suffix.lower() == ".pdf":
                    types.setdefault(url, set()).add("pdf")
    return types


def inspect_booklet_media(content, types):
    if types == {"pdf"}:
        verified_pdf(content)
        return {"format": "application/pdf"}
    if types != {"image"}:
        raise ValueError("Die Broschüre verwendet dieselbe Datei mit widersprüchlichem Inhaltstyp")
    _, mime, _ = verified_image(content)
    with Image.open(BytesIO(content)) as image:
        return {"format": mime, "width": image.width, "height": image.height}


def verify_booklet_media(state, read):
    cache = {}
    for url, kinds in booklet_media_types(state["documents"].values()).items():
        receipt = state["resources"][url]
        if receipt["status"] != "CAPTURED":
            continue
        key = receipt["sha256"], tuple(sorted(kinds))
        old = receipt.get("media_verification", {})
        assessment = old.get("assessment")
        if isinstance(assessment, dict) and old.get("proof") == inventory_digest([1, *key, assessment]):
            cache[key] = assessment
        if key not in cache:
            content = read(receipt)
            try:
                cache[key] = {"status": "VERIFIED", **inspect_booklet_media(content, kinds)}
            except (OSError, ValueError) as error:
                cache[key] = {"status": "UNCONFIRMED", "reason": str(error)[:400]}
        result = cache[key]
        state["resources"][url] = {**receipt, "media_verification": {"assessment": result, "proof": inventory_digest([1, *key, result])}}
