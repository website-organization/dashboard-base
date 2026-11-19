import re
from urllib.parse import urlencode, urljoin, urlsplit

from app.media_process import MediaHttpUnavailable, MediaImageUnavailable, MediaUnavailable, collect_public_media
from app.source_function_inventory import inventory_digest


def declared_image_recoveries(source):
    result = {}
    for page_index, page in enumerate(source["pages"]):
        missing = [entry["url"] for entry in page.get("media", []) if entry.get("kind") == "img"]
        for element in page.get("interactive_elements", []):
            values = element.get("attributes", {})
            identifier, variant = values.get("data-nxs-id", ""), values.get("data-nxs-s", "")
            if element.get("tag") != "img" or not re.fullmatch(r"[1-9][0-9]{0,8}", identifier) or variant not in {"1", "2", "3", "4"}:
                continue
            for address in missing:
                parsed = urlsplit(address)
                if parsed.query or parsed.fragment or parsed.path.rsplit("/", 1)[-1] != variant + "_":
                    continue
                if values.get("src") not in {variant + "_", address}:
                    continue
                candidate = urljoin(address, "cmsimage.asp?" + urlencode({"id": identifier, "fkt": variant}))
                previous = result.get(address)
                if previous and previous["url"] != candidate:
                    raise MediaUnavailable("Defekte Originalbildadresse besitzt widersprüchliche CMS-Bildzuordnungen")
                result[address] = {
                    "kind": "DECLARED_CMS_IMAGE",
                    "url": candidate,
                    "source_page": page_index,
                    "source_element_sha256": inventory_digest(element),
                    "asset_id": identifier,
                    "variant": variant,
                }
    return result


def collect_source_image(request):
    url, optional, recovery, *empty_fallback = request
    try:
        return url, collect_public_media(url)
    except MediaImageUnavailable as error:
        if empty_fallback == [True] and error.response["final_url"] == url:
            return url, ({"source_unavailable": error.response}, b"")
        if not optional:
            raise
        return url, None
    except MediaHttpUnavailable as error:
        if error.status not in {404, 410}:
            if optional:
                return url, None
            raise
        if recovery:
            metadata, content = collect_public_media(recovery["url"])
            if metadata["final_url"] != recovery["url"] or not metadata["content_type"].startswith("image/"):
                raise MediaUnavailable("Deklarierte CMS-Bildquelle lieferte kein gebundenes Originalbild") from None
            evidence = {**recovery, "original_url": url, "original_status": error.status, "sha256": metadata["sha256"], "bytes": len(content)}
            return url, ({**metadata, "source_recovery": evidence}, content)
        return url, None
    except MediaUnavailable:
        if not optional:
            raise
        return url, None
