from urllib.parse import unquote, urljoin, urlsplit

from app.media_css import css_resources
from app.media_document import MediaDocument
from app.website_validation import SiteValidationError


def check_media_references(workspace, pending_media=()):
    files, issues = workspace.files(), []
    for path, content in files.items():
        if path.endswith((".html", ".svg")):
            parser = MediaDocument("https://website.invalid/" + path)
            try:
                parser.feed(content.decode("utf-8"))
                parser.close()
            except ValueError:
                issues.append({"path": path, "code": "media-css-unreadable"})
                continue
            references = parser.references
            if parser.has_base:
                issues.append({"path": path, "code": "media-base-not-local"})
        elif path.endswith(".css"):
            try:
                references = [{"url": value, "base": "https://website.invalid/" + path} for value, _ in css_resources(content.decode("utf-8"))]
            except ValueError:
                issues.append({"path": path, "code": "media-css-unreadable"})
                continue
        else:
            continue
        for entry in references:
            value = entry["url"].strip()
            if value.startswith("#"):
                continue
            try:
                parsed = urlsplit(urljoin(entry["base"], value))
                local = parsed.scheme == "https" and parsed.netloc == "website.invalid"
                local = local and not urlsplit(value).scheme and not value.startswith("//")
                local = local and "\\" not in value and not any(ord(character) < 32 or ord(character) == 127 for character in value)
                target = unquote(parsed.path.lstrip("/"))
            except ValueError:
                local, target = False, ""
            if not local:
                issues.append({"path": path, "code": "media-must-be-local"})
            elif target not in files and target not in pending_media:
                issues.append({"path": path, "code": "local-media-missing", "target": target[:150]})
    if issues:
        raise SiteValidationError({"step": "media-references", "issues": issues[:30]})
    return {"static_media_references": "PASSED"}
