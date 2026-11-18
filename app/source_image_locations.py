from urllib.parse import parse_qsl, urlencode, urlsplit


def image_variant_key(address):
    parsed = urlsplit(address)
    fields = parse_qsl(parsed.query, keep_blank_values=True)
    values = dict(fields)
    if (
        parsed.path.casefold() not in {"/cmsimage.asp", "/nextshopcms/cmsimage.asp"}
        or len(values) != len(fields)
        or not values.get("id", "").isdigit()
        or values.get("size") not in {"1", "2", "3"}
    ):
        return address
    return parsed.scheme, parsed.netloc, parsed.path, tuple(sorted((key, value) for key, value in fields if key != "size"))


def larger_original_url(address):
    if isinstance(image_variant_key(address), str):
        return None
    parsed = urlsplit(address)
    values = parse_qsl(parsed.query, keep_blank_values=True)
    if dict(values)["size"] == "3":
        return None
    return parsed._replace(query=urlencode([(key, "3" if key == "size" else value) for key, value in values])).geturl()
