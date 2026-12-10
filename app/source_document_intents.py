from app.source_function_inventory import inventory_digest


def prepare_document_intents(progress, kind):
    from app.source_page_browser import document_bindings

    bindings = document_bindings(progress.state, kind)
    field = "linked_booklets" if kind == "booklet" else "linked_model_documents"
    browser = "linked_booklet_browser" if kind == "booklet" else "linked_model_browser"
    archive = progress.state.get(field, {})
    pages = {}
    for url, binding in bindings.items():
        document = archive["documents"][url]
        evidence = {
            key: document[key]
            for key in ("document_sha256", "config", "pages", "page_image_candidates", "actions", "model_information")
            if key in document
        }
        pages[url] = {
            "binding": binding,
            "capture_scope": "FUNCTION_INTENT",
            "execution_verified": False,
            "intended_behavior": "Broschürenseiten lesen, blättern und konfigurierte Link- und Bildaktionen anbieten"
            if kind == "booklet"
            else "Zugeordnetes 3D-Modell anzeigen und die in der Originalkonfiguration deklarierte Bedienung übernehmen",
            "evidence": evidence,
        }
    result = {
        "source_sha256": inventory_digest(bindings),
        "pages": pages,
        "unavailable": {},
        "current": None,
        "complete": True,
        "capture_scope": "FUNCTION_INTENT",
        "execution_verified": False,
        "pipeline_round": progress.state.get("pipeline", {}).get("round", 0),
    }
    if kind == "model":
        result["documents"] = archive.get("archive_identity")
    if progress.state.get(browser) != result:
        progress.save("SOURCE_RESOURCES", **{browser: result})
    return result
