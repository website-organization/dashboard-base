from app.source_audit_requests import original_audit_requests
from app.source_function_inventory import inventory_digest
from app.source_rendered_forms import validated_rendered_forms


def collect_original_view(page, view):
    document = view["document"]
    fields = {"title", "language", "texts", "links", "media", "controls", "frames"}
    if not isinstance(document, dict) or not fields <= set(document) <= fields | {"forms"}:
        raise ValueError("Originalbrowser benötigt ein vollständiges gerendertes Dokument")
    if "forms" in document:
        if view.get("interactions", {}).get("scope") != "FUNCTION_INTENT":
            raise ValueError("Formularverträge gehören nur zur beauftragten Funktionserfassung")
        validated_rendered_forms(document, page["url"])
    for name, limit in [("texts", 8192), ("links", 2048), ("media", 2048), ("controls", 2048), ("frames", 32)]:
        if not isinstance(document[name], list) or len(document[name]) > limit:
            raise ValueError("Gerenderter Originalbestand überschreitet seine begrenzte Elementmenge")
    strings = [document["title"], document["language"], *document["texts"], *document["frames"]]
    if any(not isinstance(value, str) or len(value) > 8192 for value in strings):
        raise ValueError("Gerenderter Originalbestand benötigt begrenzte Textwerte")
    for entry in document["links"]:
        if (
            not isinstance(entry, dict)
            or set(entry) != {"url", "text"}
            or any(not isinstance(value, str) or len(value) > 8192 for value in entry.values())
        ):
            raise ValueError("Originalbrowser benötigt begrenzte tatsächliche Links")
    for entry in document["controls"]:
        if not isinstance(entry, dict) or set(entry) != {"tag", "attributes", "text"} or not isinstance(entry["attributes"], dict):
            raise ValueError("Originalbrowser benötigt vollständige tatsächliche Bedienelemente")
        if len(entry["attributes"]) > 128 or any(not isinstance(value, str) or len(value) > 8192 for value in entry["attributes"].values()):
            raise ValueError("Gerendertes Originalbedienelement überschreitet seine Attributgrenzen")
    findings = []

    def finding(kind, value):
        if len(findings) >= 4096:
            raise ValueError("Originalbeobachtungen überschreiten ihre begrenzte Menge")
        findings.append({"id": "finding-" + inventory_digest({"kind": kind, "value": value}), "kind": kind, "value": value})

    if not isinstance(view["errors"], list):
        raise ValueError("Originalbrowser benötigt begrenzte tatsächliche Ressourcenbefunde")
    for request in original_audit_requests(view["requests"]):
        if request["status"] != "ARCHIVED":
            finding("RESOURCE_" + request["status"], request)
    for error in view["errors"]:
        if not isinstance(error, str) or not error.startswith("ORIGINAL_") or len(error) > 500:
            raise ValueError("Originalbrowser meldet keinen begrenzten Ausführungsbefund")
        finding("RENDER_ERROR", error)
    for unavailable in view.get("lightbox", {}).get("unavailable", []):
        finding("ORIGINAL_CONTROL_EMPTY", unavailable)
    return findings
