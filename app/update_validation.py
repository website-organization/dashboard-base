import re
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit

from app.agent_files import media_extensions
from app.pipeline_check_collection import collect_check, require_no_findings
from app.source_document import SourceDocument
from app.source_preservation import form_signature
from app.source_text_constants import rendered_source_files
from app.update_content_assessment import assess_update_content
from app.website_validation import SiteValidationError


def message_urls(text):
    urls = {value.rstrip(".,;!?)]}") for value in re.findall(r"(?:https?://|mailto:|tel:)[^\s<>\"']+", text)}
    urls.update("mailto:" + address for address in re.findall(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", text))
    urls.update("tel:" + re.sub(r"[^+0-9]", "", number) for number in re.findall(r"(?<!\w)\+[1-9][\d ()/-]{5,25}\d", text))
    return sorted(urls)


def website_documents(workspace, findings=None):
    documents = {}
    issues = [] if findings is None else findings
    for name, content in rendered_source_files(workspace.files()).items():
        if not name.endswith(".html"):
            continue

        def parse_document(name=name, content=content):
            parser = SourceDocument("https://website.invalid/" + name, include_hidden=False)
            parser.feed(content.decode("utf-8"))
            parser.close()
            documents[name] = parser.document()

        collect_check("update_document", name, parse_document, issues)
    if findings is None:
        require_no_findings("update_documents", issues)
    return documents


def update_source(workspace, request):
    documents = website_documents(workspace)
    urls = message_urls(request)
    pages = [{**page, "target_path": path} for path, page in documents.items()]
    return {"pages": pages, "documents": documents, "request_urls": urls, "request": request}


def check_updated_website(workspace, source, plan=None, restored=False):
    issues = []
    documents = website_documents(workspace, issues)
    files = workspace.files()
    allowed = set(source["request_urls"]) | {link["url"] for page in source["documents"].values() for link in page["links"]}
    original_forms = {form_signature(form) for page in source["documents"].values() for form in page["forms"]}
    forms = {form_signature(form) for page in documents.values() for form in page["forms"]}
    if not original_forms <= forms:
        issues.append({"path": "index.html", "code": "existing-form-removed"})
    if not forms <= original_forms:
        issues.append({"path": "index.html", "code": "unrequested-form"})
    for path, page in documents.items():
        if not page.get("viewport"):
            issues.append({"path": path, "code": "responsive-viewport-missing"})
        for link in page["links"]:
            address = urlsplit(link["url"])
            if address.hostname == "website.invalid":
                target = unquote(address.path.lstrip("/") or "index.html")
                target += "index.html" if target.endswith("/") else ""
                destination = documents.get(target)
                fragment = unquote(address.fragment)
                asset = target in files and PurePosixPath(target).suffix.lower() in media_extensions
                fragment_valid = not fragment or bool(destination and (fragment.lower() == "top" or fragment in destination["anchors"]))
                if link.get("absolute") or destination is None and not asset or not fragment_valid:
                    issues.append({"path": path, "code": "local-link-broken"})
            elif link["url"] not in allowed:
                issues.append({"path": path, "code": "unrequested-external-link"})
    if not restored:
        collect_check("update_content", "Website", lambda: assess_update_content(source, documents, plan), issues)
    if issues:
        raise SiteValidationError({"step": "update-content", "issues": issues})
    return {"update_scope": "PASSED", "local_links": "PASSED", "existing_forms": "PASSED", "viewport": "PASSED"}
