def source_viewer_progress(review):
    viewer_docs = review.get("linked_model_documents", {}).get("documents", {})
    models = review.get("linked_model_assets", {}).get("resources", {})
    viewers = ""
    if viewer_docs:
        captured = sum("document_sha256" in entry for entry in viewer_docs.values())
        inspected = sum(entry.get("status") == "GLB_INSPECTED" for entry in models.values())
        viewers = f" · {captured} verlinkte 3D-Ansichten gesichert · {inspected} Modelldateien geometrisch geprüft"
        browser = review.get("linked_model_browser", {})
        if browser:
            results = browser.get("pages", {})
            observations = [row["model_responses"] for row in results.values()]
            passed = sum(len(views) == 2 and all(v["controls_confirmed"] and v["models_loaded"] for v in views) for views in observations)
            viewers += f" · {len(results)} Viewer im Browser geprüft, davon {passed} mit bestätigter Bedienung"
            if browser.get("current"):
                viewers += " · Aktuell: " + browser["address"]
    booklets = review.get("linked_booklets", {})
    if booklets:
        documents = booklets["documents"].values()
        pages_in_books = sum(document.get("pages", 0) for document in documents)
        reached = sum(row["status"] == "CAPTURED" for row in booklets["resources"].values())
        viewers += f" · Blätterbroschüren: {len(booklets['documents'])} Dokumente, {pages_in_books} konfigurierte Seiten, {reached} Dateien gesichert"
        browser = review.get("linked_booklet_browser", {})
        if browser:
            views = [view for row in browser["pages"].values() for view in row.get("navigation", [])]
            confirmed = sum(view["pages_reached"] for view in views)
            actions = sum(action["verified"] for view in views for action in view.get("actions", []))
            total_actions = 2 * sum(len(document.get("actions", [])) for document in documents)
            zoom = sum(view.get("zoom_verified", False) for view in views)
            total_views = 2 * sum(bool(document.get("pages")) for document in documents)
            viewers += f" · {confirmed}/{2 * pages_in_books} Seiten in Desktop- und Mobilansichten aufgerufen"
            viewers += f" · {actions}/{total_actions} Foto- und Linkaktionen bestätigt"
            viewers += f" · Zoom und Zurücksetzen auf {zoom}/{total_views} Ansichten bestätigt"
            if browser.get("current"):
                viewers += " · Aktuell: " + browser["address"]
    return viewers
