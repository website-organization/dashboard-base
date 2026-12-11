import re
from urllib.parse import parse_qsl, urlsplit


def image_family(url):
    parsed = urlsplit(url)
    path = parsed.path
    path = re.sub(r"/(?:s|thumbs|thumbnails)/", "/", path, flags=re.IGNORECASE)
    path = re.sub(r"/(?:tn(?=\d)|thumb_|\.thumb_)", "/", path, flags=re.IGNORECASE)
    path = re.sub(r"_thumbnail(?=\.[^.]+$)", "", path, flags=re.IGNORECASE)
    path = re.sub(r"-\d+x\d+(?=\.[^.]+$)", "", path)
    if "/.cm4all/uproc.php/" in path:
        path = re.sub(r"/picture-\d+$", "/picture", path)
    fields = parse_qsl(parsed.query)
    ignored = {"v", "_", "width", "height"}
    if path.casefold() in {"/cmsimage.asp", "/nextshopcms/cmsimage.asp"} and dict(fields).get("id", "").isdigit():
        ignored.add("size")
    resized = dict(fields).get("rex_resize", "")
    if path == "/index.php" and (match := re.fullmatch(r"(?:\d+[a-z]*__)+(.+)", resized)):
        path = "/files/" + match[1]
        ignored.add("rex_resize")
    query = tuple(sorted((key, value) for key, value in fields if key not in ignored))
    return parsed.hostname.removeprefix("www.") if parsed.hostname else "", path, query


def media_order_sources(order, library):
    available = [entry for entry in library if not entry.get("prepared_from")]
    matches = [entry for entry in available if set(order["source_urls"]) & {entry["url"], *entry.get("source_urls", [])}]
    if not matches:
        return None, []
    original = max(matches, key=lambda entry: (entry.get("width") or 0) * (entry.get("height") or 0))
    instruction = order.get("instruction", "")
    references = re.findall(r"https?://[^\s;]+", instruction)
    explicit = [entry for entry in available if entry["url"] in references and entry not in matches]
    family = image_family(original["url"])
    related = [entry for entry in available if image_family(entry["url"]) == family]
    candidates = explicit or related or matches
    master = max(candidates, key=lambda entry: (entry.get("width") or 0) * (entry.get("height") or 0))
    return master, matches
