from urllib.parse import urldefrag, urlsplit

from app.source_booklet_documents import linked_booklets
from app.source_booklet_media import booklet_media_types
from app.source_booklet_replay import booklet_binding


def planning_observation(view):
    zoom = view.get("zoom") if view.get("zoom_verified") else None
    sizes = {phase: [round(zoom[phase][axis]) for axis in ("width", "height")] for phase in ("before", "enlarged")} if zoom else {}
    return {
        "width": view["width"],
        "pages_reached": view["pages_reached"],
        "returned_to": view["returned_to"],
        "zoom_verified": view.get("zoom_verified", False),
        **({"zoomed_page_image": zoom["image"], "display_size_css_px": sizes} if zoom else {}),
        "navigation_verified": view["navigation_verified"],
        "issue": view["issue"],
        "verified_actions": [action["index"] for action in view["actions"] if action["verified"]],
        "unconfirmed_actions": [
            {"index": action["index"], "issue": action["issue"] or "Originalziel nicht bestätigt"}
            for action in view["actions"]
            if not action["verified"]
        ],
    }


def include_booklet_evidence(context, review, page):
    if not page or not (archive := review.get("linked_booklets")):
        return
    resources = archive["resources"]
    publications = []
    missing = {}
    for url, positions in linked_booklets(page).items():
        document = archive["documents"].get(url)
        if not document:
            continue
        evidence = {**document, "original_link_positions": positions}
        publications.append(evidence)
        if document["status"] != "FLIP_PDF" or "pages" not in document:
            missing[url] = [document["status"]]
            continue
        assets = set(document["page_image_candidates"]) | set(document["fallback_links"])
        for action in document["actions"]:
            assets.update(urldefrag(target)[0] for target in action["targets"] if urlsplit(target).scheme in {"http", "https"})
        evidence["archive_resources"] = {address: resources.get(address, {"status": "MISSING"}) for address in sorted(assets)}
        required_media = booklet_media_types([document])
        issues = [
            address
            for address, result in evidence["archive_resources"].items()
            if result["status"] != "CAPTURED"
            or address in required_media
            and result.get("media_verification", {}).get("assessment", {}).get("status") != "VERIFIED"
        ]
        browser = review.get("linked_booklet_browser", {}).get("pages", {}).get(url)
        if browser and browser.get("capture_scope") == "FUNCTION_INTENT" and browser.get("binding") == booklet_binding(document, archive):
            evidence["function_intent"] = browser
            evidence["execution_verified"] = False
        elif browser and browser.get("binding") in {booklet_binding(document, archive), booklet_binding(document, archive, policy=2)}:
            views = browser.get("navigation", [])
            evidence["browser_source_binding"] = browser["binding"]
            evidence["browser_navigation"] = [planning_observation(view) for view in views]
            evidence["browser_navigation_verified"] = [v["width"] for v in views] == [1440, 390] and all(v["navigation_verified"] for v in views)
            evidence["browser_actions_verified"] = evidence["browser_navigation_verified"] and all(
                len(v.get("actions", [])) == len(document["actions"]) and all(a["verified"] for a in v["actions"]) for v in views
            )
            evidence["browser_zoom_verified"] = evidence["browser_navigation_verified"] and all(view.get("zoom_verified") for view in views)
            if evidence["browser_actions_verified"] and evidence["browser_zoom_verified"] and not issues:
                evidence["verified_original_entry"] = {"href": url, "binding": browser["binding"], "original_link_positions": positions}
            if not evidence["browser_zoom_verified"]:
                issues.append("Vergrößern und Zurücksetzen des Originalseitenbilds noch nicht auf beiden Ansichten bestätigt")
            if not evidence["browser_actions_verified"]:
                issues.append("Mindestens eine Broschürenaktion benötigt ihren bestätigten Klick- oder Touch-Nachweis")
            if not evidence["browser_navigation_verified"]:
                issues.append(browser.get("failure") or "Blättern mit Maus und Touch am Original nicht vollständig nachgewiesen")
        else:
            issues.append("Desktop- und Mobilnachweis fehlt für diese Fassung der Originalbroschüre")
        if not all(action["supported"] for action in document["actions"]):
            issues.append("Originalaktion ohne bestätigte Zuordnung")
        if issues:
            missing[url] = issues
    if publications:
        context["linked_booklets"] = publications
        context["linked_booklet_acceptance"] = (
            "Die Blätterbroschüren sind eigene Sprachfassungen. Ordne jedem Original-Cover seinen vollständigen Einstieg zu. "
            "Erhalte alle Seitenbilder, deren Reihenfolge, die klickbaren Bildbereiche, Fotogalerien, Downloads und sonstigen Linkziele. "
            "Belege die Zuordnung mit pages, actions und archive_resources. Die gesicherten Dateien und konfigurierten Aktionen "
            "belegen Inhalte und Herkunft. Der Bediennachweis erfordert Öffnen, Blättern und die zugeordneten Funktionen auf Desktop und Mobil. "
            "browser_navigation_verified belegt die Seitenfolge und Rückwärtsnavigation. "
            "browser_actions_verified belegt die jeweils zugeordneten Foto-, Download- und Linkaktionen. "
            "browser_zoom_verified belegt Vergrößern und Zurücksetzen. display_size_css_px trennt normale Anzeige und vom Besucher ausgelösten Zoom. "
            "verified_original_entry ist der bediente Originaleinstieg für ein ursprünglich extern verlinktes Heft. "
            "Dieser Einstieg lässt sich als normaler, sichtbarer Link am passenden Cover übernehmen. Plane den genauen href, eine eindeutige "
            "Beschriftung in der Seitensprache mit Zielsprache, Tastaturbedienung und die Prüfung des Linkziels auf beiden Ansichten. "
            "Die belegte Leserfunktion bleibt am ursprünglichen Ziel erreichbar. Bei einer lokal nachgebauten Leserfunktion dagegen "
            "müssen deren konkrete Dateien, Bedienung und Medienbindung eigenständig nachgewiesen werden."
        )
    if missing:
        context["missing_source_information"]["linked_booklets"] = missing
    if review.get("source_intent_policy") == 1 and publications:
        context["linked_booklet_acceptance"] = (
            "Erhalte die belegten Broschürenseiten, ihre Reihenfolge, die konfigurierten Bildbereiche, Downloads und Linkziele. "
            "Konfiguration und gesicherte Dateien belegen die gewollte Leserfunktion. Ein Bediennachweis der Originalwebsite ist nicht erforderlich. "
            "Unklare oder fehlende Inhalte konkret benennen. Behaupte keine geprüfte Originalausführung; plane eine funktionierende neue Bedienung."
        )


def generation_booklet_entries(review, page):
    context = {"missing_source_information": {}}
    include_booklet_evidence(context, review, page)
    return [entry["verified_original_entry"] for entry in context.get("linked_booklets", []) if "verified_original_entry" in entry]
