import posixpath
import re
from urllib.parse import unquote

from flask import Response, request


def release_access(publication, production=False):
    if not publication:
        return Response(status=403)
    slug = publication.get("slug", "")
    if not isinstance(slug, str) or len(slug) > 80 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        return Response(status=403)
    if publication.get("mode") == "LIVE":
        return Response(status=204, headers={"X-Website-Release": "working", "X-Website-Slug": slug})
    release = f"{publication['sequence']:012d}-{publication['commit']}"
    path = posixpath.normpath("/" + unquote(request.headers.get("X-Website-Uri", "/").split("?", 1)[0]).lstrip("/"))
    selected = re.match(r"^/_releases/([0-9]{12}-[0-9a-f]{40})/", path)
    if selected and selected[1] != release and (not production or int(selected[1].split("-", 1)[0]) >= publication["sequence"]):
        return Response(status=403)
    return Response(status=204, headers={"X-Website-Release": release, "X-Website-Slug": slug})
