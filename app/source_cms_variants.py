import re
from urllib.parse import parse_qsl, urlencode, urlsplit


def cms_variant_family(address):
    parsed = urlsplit(address)
    fields = parse_qsl(parsed.query, keep_blank_values=True)
    values = dict(fields)
    if (
        parsed.scheme not in {"https", "http"}
        or parsed.username
        or parsed.password
        or parsed.fragment
        or parsed.path.casefold() not in {"/cmsimage.asp", "/nextshopcms/cmsimage.asp"}
        or len(values) != len(fields)
        or not set(values) <= {"id", "size", "fkt"}
        or not re.fullmatch(r"[1-9][0-9]{0,8}", values.get("id", ""))
        or any(values[key] not in {"1", "2", "3", "4"} for key in values.keys() - {"id"})
    ):
        return None
    return parsed.scheme, parsed.netloc.casefold(), parsed.path.casefold(), values["id"]


def cms_quality_candidate(address):
    if cms_variant_family(address) is None:
        return None
    parsed = urlsplit(address)
    values = dict(parse_qsl(parsed.query, keep_blank_values=True))
    candidate = parsed._replace(query=urlencode({"id": values["id"], "fkt": "1"})).geturl()
    return candidate if candidate != address else None
