import posixpath
import re
from urllib.parse import unquote

from flask import Response, request


def release_access(publication, production=False):
    if not publication:
        return Response(status=403)
    release = f"{publication['sequence']:012d}-{publication['commit']}"
    path = posixpath.normpath("/" + unquote(request.headers.get("X-Website-Uri", "/").split("?", 1)[0]).lstrip("/"))
    selected = re.match(r"^/_releases/([0-9]{12}-[0-9a-f]{40})/", path)
    if selected and selected[1] != release and (not production or int(selected[1].split("-", 1)[0]) >= publication["sequence"]):
        return Response(status=403)
    return Response(status=204, headers={"X-Website-Release": release})
