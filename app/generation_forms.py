from urllib.parse import parse_qsl, urlsplit, urlunsplit

from app.source_document import SourceDocument
from app.source_form_signature import form_signature
from app.source_navigation_forms import original_navigation_forms
from app.source_original_links import original_link_targets
from app.website_validation import SiteValidationError


def source_navigation_form_hints(page):
    result = []
    for link in page.get("links", []):
        parsed = urlsplit(link["url"])
        if parsed.scheme not in {"http", "https"} or not parsed.query or parsed.fragment:
            continue
        result.append(
            {
                "url": link["url"],
                "action": urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", "")),
                "method": "get",
                "ordered_hidden_fields": [{"name": name, "value": value} for name, value in parse_qsl(parsed.query, keep_blank_values=True)],
                "label": link["text"],
            }
        )
    return result


def check_generation_forms(response, source):
    allowed = original_link_targets(source)
    signatures = {form_signature(form) for page in source["pages"] for form in page.get("forms", [])}
    issues = []
    for entry in response["files"]:
        if not entry["path"].endswith(".html"):
            continue
        parser = SourceDocument("https://website.invalid/" + entry["path"], include_hidden=False)
        parser.feed(entry["content"])
        parser.close()
        navigations = original_navigation_forms(entry["content"], entry["path"], allowed)
        for index, form in enumerate(parser.document()["forms"]):
            if index not in navigations and form_signature(form) not in signatures:
                issues.append({"path": entry["path"], "code": "unexpected-form", "form_index": index})
    if issues:
        raise SiteValidationError({"step": "content", "issues": issues[:30], "issue_count": len(issues)})
