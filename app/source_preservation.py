from urllib.parse import unquote, urldefrag, urlsplit

from app.form_feedback import form_repair_feedback
from app.pipeline_check_collection import collect_check
from app.rebuild_static_aliases import static_alias_link_issues
from app.source_catalog_content import check_catalog_mounts
from app.source_catalog_contract import missing_catalog_states
from app.source_document import SourceDocument
from app.source_empty_link_decisions import approved_empty_link_omissions
from app.source_errors import SourceFunctionUnavailable as SourceFunctionUnavailable
from app.source_form_signature import form_signature
from app.source_map_mounts import check_map_mounts
from app.source_navigation_forms import original_navigation_forms
from app.source_original_links import original_link_targets
from app.source_page_scope import source_page_documents
from app.source_recovery_links import recovery_reference_links
from app.source_resource_links import bound_resource_links, preserved_link_targets
from app.source_routes import page_routes, routed_address, unsupported_functions
from app.source_runtime_links import panorama_runtime_link
from app.source_runtime_texts import panorama_runtime_texts, source_runtime_texts
from app.source_text_normalization import normalized_text as normalized_text
from app.source_umap_contract import missing_umap_maps
from app.website_validation import SiteValidationError


def check_source_functions(source):
    maps = missing_umap_maps(source)
    if maps:
        raise SourceFunctionUnavailable(f"Originalkarte einschließlich ihrer Standorte und Kontaktinformationen fehlt noch: {maps[0]['url']}")
    missing = missing_catalog_states(source)
    if missing:
        raise SourceFunctionUnavailable(f"{len(missing)} nachgeladene Originalzustände fehlen, etwa {missing[0]['label']} auf {missing[0]['url']}")
    if unsupported_functions(source):
        raise SourceFunctionUnavailable("Originalformular benötigt eine gesonderte Übernahme seiner Server- oder Sitzungsfunktion")


def check_source_preservation(workspace, source, resource_bindings=(), catalog_bindings=(), map_bindings=(), review=None):
    issues = []
    collect_check("catalog_mounts", "Website", lambda: check_catalog_mounts(workspace, source, catalog_bindings), issues)
    collect_check("map_mounts", "Website", lambda: check_map_mounts(workspace, source, map_bindings), issues)
    omissions = collect_check("original_omissions", "Website", lambda: approved_empty_link_omissions(review, source), issues) or {}
    documents, navigations = {}, {}
    files = workspace.files()
    resources = bound_resource_links(files, resource_bindings)
    routes = page_routes(source)
    languages = {routes[page["url"]]: page.get("language", "").casefold() for page in source["pages"]}
    allowed_navigation = original_link_targets(source)
    for name, content in files.items():
        if not name.endswith(".html"):
            continue
        parser = SourceDocument("https://website.invalid/" + name, include_hidden=False)
        parser.feed(content.decode("utf-8"))
        parser.close()
        documents[name] = parser.document()
        navigations[name] = original_navigation_forms(content.decode("utf-8"), name, allowed_navigation)
    issues.extend(static_alias_link_issues(review, source, routes, documents))
    original_links, original_forms, runtime_links = set(), set(), False
    original_links.update(allowed_navigation | recovery_reference_links(workspace, source, resource_bindings))
    for page_index, page in enumerate(source["pages"]):
        runtime_texts = {normalized_text(value) for value in source_runtime_texts(page)}
        runtime_links |= bool(panorama_runtime_texts(page))
        path = routes[page["url"]]
        own = source_page_documents(path, documents).values()
        visible = normalized_text(" ".join(value for document in own for value in document["text"]))
        links = {target for document in own for link in document["links"] for target in preserved_link_targets(link["url"], resources)}
        links.update(address for name in source_page_documents(path, documents) for address in navigations[name].values())
        forms = {form_signature(form) for document in own for form in document["forms"]}
        if path not in documents:
            issues.append({"path": path, "code": "original-page-missing", "source_page": page_index})
        elif page.get("language") and page["language"].casefold() != documents[path].get("language", "").casefold():
            issues.append({"path": path, "code": "original-language-changed", "source_page": page_index})
        for text_index, value in enumerate(page["text"]):
            if normalized_text(value) not in visible and normalized_text(value) not in runtime_texts:
                issues.append({"path": path, "code": "original-text-missing", "source_page": page_index, "text_index": text_index})
        for link_index, link in enumerate(page["links"]):
            address = routed_address(link["url"], routes)
            original_links.add(address)
            dynamic = False
            try:
                dynamic = panorama_runtime_link(page, link)
            except ValueError:
                issues.append({"path": path, "code": "original-runtime-link-invalid", "source_page": page_index, "link_index": link_index})
            runtime_links |= dynamic
            if link_index in omissions.get(page_index, set()):
                if address in links:
                    issues.append({"path": path, "code": "omitted-original-link-still-present", "source_page": page_index, "link_index": link_index})
                continue
            if address not in links and not dynamic:
                issues.append({"path": path, "code": "original-link-missing", "source_page": page_index, "link_index": link_index})
                issues[-1].update(original_url=link["url"], expected_url=address, label=link["text"])
            destination = routes.get(urldefrag(link["url"])[0])
            language = languages.get(destination)
            if language and languages[path] and language != languages[path]:
                own_links = {entry["url"] for entry in documents.get(path, {}).get("links", [])}
                if address not in own_links:
                    issues.append({"path": path, "code": "original-language-link-changed", "source_page": page_index, "link_index": link_index})
        for form_index, form in enumerate(page["forms"]):
            signature = form_signature(form)
            original_forms.add(signature)
            if signature not in forms:
                issues.append(
                    {
                        "path": path,
                        "code": "original-form-changed",
                        "source_page": page_index,
                        "form_index": form_index,
                        "form_difference": form_repair_feedback(form, documents.get(path, {}).get("forms", []), form_index),
                    }
                )
    for path, page in documents.items():
        if not page.get("viewport"):
            issues.append({"path": path, "code": "responsive-viewport-missing"})
        for link_index, link in enumerate(page["links"]):
            address = urlsplit(link["url"])
            if address.hostname == "website.invalid":
                target = unquote(address.path.lstrip("/") or "index.html")
                if target.endswith("/"):
                    target += "index.html"
                destination = documents.get(target)
                if link.get("absolute"):
                    issues.append({"path": path, "code": "invalid-local-host"})
                fragment = unquote(address.fragment)
                resource = not target.endswith(".html") and not fragment and bool(files.get(target))
                missing = destination is None and not resource
                invalid_fragment = destination is not None and fragment and fragment.lower() != "top" and fragment not in destination["anchors"]
                if missing or invalid_fragment:
                    issues.append({"path": path, "code": "local-link-broken", "link_index": link_index, "target_path": target, "fragment": fragment})
            elif link["url"] not in original_links:
                issues.append({"path": path, "code": "unexpected-external-link"})
        if any(index not in navigations[path] and form_signature(form) not in original_forms for index, form in enumerate(page["forms"])):
            issues.append({"path": path, "code": "unexpected-form"})
    if issues:
        feedback = {"step": "content", "issues": issues}
        raise SiteValidationError(feedback)
    return {
        **({"original_location_maps": "PENDING"} if map_bindings else {}),
        **({"original_catalogs": "PENDING"} if any(page.get("catalog_states") for page in source["pages"]) else {}),
        "original_text": "PASSED",
        "original_links": "PASSED",
        "original_runtime_links": "PENDING" if runtime_links else "NOT_REQUIRED",
        "original_forms": "PASSED",
        "viewport": "PASSED",
        "form_submission": "PENDING" if original_forms else "NOT_REQUIRED",
    }
