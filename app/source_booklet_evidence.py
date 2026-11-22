from urllib.parse import urldefrag, urlsplit

from app.source_booklet_documents import linked_booklets
from app.source_booklet_media import booklet_media_types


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
            "Wird der Originalviewer weiterverwendet, plane eine zugängliche Linkbeschriftung mit Zielsprache und die konkrete Browserprüfung."
        )
    if missing:
        context["missing_source_information"]["linked_booklets"] = missing
