import re
from pathlib import PurePosixPath
from urllib.parse import parse_qsl, urlencode, urlsplit


def image_variant_key(address):
    parsed = urlsplit(address)
    fields = parse_qsl(parsed.query, keep_blank_values=True)
    values = dict(fields)
    if (
        parsed.path.casefold() not in {"/cmsimage.asp", "/nextshopcms/cmsimage.asp"}
        or len(values) != len(fields)
        or not values.get("id", "").isdigit()
        or not (values.get("size") in {"1", "2", "3", "4"} or "size" not in values and values.get("fkt") == "2")
    ):
        return address
    return parsed.scheme, parsed.netloc, parsed.path, tuple(sorted((key, value) for key, value in fields if key != "size"))


def larger_original_url(address):
    if isinstance(image_variant_key(address), str):
        parsed = urlsplit(address)
        path = PurePosixPath(parsed.path)
        if parsed.query or parsed.fragment or path.suffix.casefold() not in {".png", ".jpg", ".jpeg", ".webp", ".avif"}:
            return None
        if not re.fullmatch(r"[12]_[A-Za-z0-9][A-Za-z0-9_.-]{0,119}", path.name):
            return None
        return parsed._replace(path=str(path.with_name("3_" + path.name[2:]))).geturl()
    parsed = urlsplit(address)
    values = parse_qsl(parsed.query, keep_blank_values=True)
    if dict(values).get("size") == "3":
        return None
    if "size" not in dict(values):
        values.append(("size", "3"))
    return parsed._replace(query=urlencode([(key, "3" if key == "size" else value) for key, value in values])).geturl()
