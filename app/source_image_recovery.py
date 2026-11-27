import re
from urllib.parse import urlencode, urljoin, urlsplit

from app.media_process import MediaUnavailable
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
