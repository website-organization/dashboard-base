import hashlib
import re
from urllib.parse import parse_qsl, urlsplit

missing_image_body = b"Bild konnte nicht geladen werden!"
missing_image_sha256 = hashlib.sha256(missing_image_body).hexdigest()


def missing_image_response(url, content_type, content):
    if content != missing_image_body or content_type.partition(";")[0].strip().lower() != "text/html":
        return None
    result = {"error": "missing_image", "final_url": url, "content_type": "text/html", "sha256": missing_image_sha256, "bytes": len(content)}
    return result if valid_missing_image_response(result) else None


def valid_missing_image_response(value):
    if not isinstance(value, dict) or set(value) != {"error", "final_url", "content_type", "sha256", "bytes"}:
        return False
    if value["error"] != "missing_image" or value["content_type"] != "text/html" or value["sha256"] != missing_image_sha256:
        return False
    if type(value["bytes"]) is not int or value["bytes"] != len(missing_image_body):
        return False
    url = value["final_url"]
    if not isinstance(url, str) or len(url) > 4096 or any(ord(character) < 33 or ord(character) == 127 for character in url):
        return False
    try:
        parsed = urlsplit(url)
        fields = parse_qsl(parsed.query, keep_blank_values=True)
        values = dict(fields)
        return bool(
            parsed.scheme in {"http", "https"}
            and parsed.hostname
            and parsed.username is None
            and parsed.password is None
            and parsed.port in {None, 80, 443}
            and not parsed.fragment
            and parsed.path.rsplit("/", 1)[-1].casefold() == "cmsimage.asp"
            and len(fields) == 2
            and set(values) == {"id", "fkt"}
            and re.fullmatch(r"[1-9][0-9]{0,8}", values["id"])
            and values["fkt"] in {"1", "2", "3", "4"}
        )
    except ValueError:
        return False
