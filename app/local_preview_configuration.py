import os
import re
from urllib.parse import urlsplit

from flask import current_app, has_app_context


def local_preview_enabled():
    enabled = has_app_context() and current_app.config.get("WEBSITE_LOCAL_PREVIEW") is True
    if enabled and current_app.config.get("DASHBOARD_RELEASE") != "local":
        raise ValueError("Lokale Vorschauen benötigen den lokalen Dashboard-Modus")
    return enabled


def local_preview_endpoint(url):
    if os.environ.get("WEBSITE_LOCAL_PREVIEW") != "true" or os.environ.get("DASHBOARD_RELEASE", "local") != "local":
        return False
    try:
        parsed = urlsplit(url)
        return bool(
            re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*\.preview\.localhost", parsed.hostname or "")
            and parsed.username is None
            and parsed.password is None
            and (parsed.scheme, parsed.port) in {("http", 5080), ("https", 5443)}
        )
    except (TypeError, ValueError):
        return False
