import hashlib

from app.source_audit_requests import original_audit_requests, original_request_address
from app.source_catalog_contract import catalog_controls, catalog_script_response_sha256, catalog_script_sha256, catalog_states_valid

catalog_observation_policy = 1
catalog_target_fields = {"id", "category", "language", "trigger", "url", "response_sha256"}


def original_catalog_targets(page):
    if not catalog_controls(page):
        return []
    if not page.get("catalog_states") or not catalog_states_valid(page):
        raise ValueError("Original-Produktbedienung benötigt vollständig gesicherte ursprüngliche Antwortzustände")
    return [{key: state[key] for key in catalog_target_fields} for state in page["catalog_states"]]


def catalog_request_digest(target):
    return hashlib.sha256(f'<msg kat_id="{target["category"]}" lang="{target["language"]}"/>'.encode()).hexdigest()


def validate_catalog_document(state, original, requests):
    for field, limit in [("texts", 8192), ("links", 2048), ("media", 2048)]:
        if not isinstance(state[field], list) or len(state[field]) > limit:
            raise ValueError("Original-Produktzustand überschreitet seine begrenzten Dokumentinhalte")
    if any(not isinstance(value, str) or len(value) > 65536 for value in state["texts"]):
        raise ValueError("Original-Produktzustand benötigt begrenzte tatsächliche Texte")
    for link in state["links"]:
        if not isinstance(link, dict) or set(link) != {"url", "text"}:
            raise ValueError("Original-Produktzustand benötigt vollständige tatsächlich gerenderte Links")
        if any(not isinstance(value, str) or len(value) > 8192 for value in link.values()):
            raise ValueError("Original-Produktzustand besitzt unbegrenzte Linkwerte")
    expected = {entry["url"] for entry in original["media"]}
    observed = set()
    for media in state["media"]:
        if not isinstance(media, dict) or set(media) != {"url", "alt", "width", "height", "natural_width", "natural_height"}:
            raise ValueError("Original-Produktzustand benötigt vollständige tatsächliche Bildmaße")
        original_request_address(media["url"])
        if media["url"] not in expected or not isinstance(media["alt"], str) or len(media["alt"]) > 8192:
            raise ValueError("Original-Produktzustand enthält ein fremdes Bild oder unbegrenzten Alternativtext")
        if any(type(media[key]) is not int or not 0 < media[key] <= 100000 for key in ["width", "height", "natural_width", "natural_height"]):
            raise ValueError("Original-Produktzustand benötigt sichtbare positive Bildmaße")
        if not any(entry["url"] == media["url"] and entry["status"] == "ARCHIVED" and entry["resource_type"] == "image" for entry in requests):
            raise ValueError("Original-Produktzustand benötigt exakt archivierte tatsächlich angeforderte Bildbytes")
        observed.add(media["url"])
    if observed != expected:
        raise ValueError("Original-Produktzustand hat nicht alle ursprünglichen Produktbilder sichtbar erfasst")


def validate_original_catalog_observation(value, requests, page, start, end):
    if not isinstance(value, dict) or set(value) != {"policy", "script_sha256", "script_response_sha256", "states"}:
        raise ValueError("Original-Produktbedienung benötigt vollständige tatsächliche Zustandsnachweise")
    if type(value["policy"]) is not int or value["policy"] != catalog_observation_policy or value["script_sha256"] != catalog_script_sha256:
        raise ValueError("Original-Produktbedienung besitzt keine unterstützte Skript- oder Beobachtungsidentität")
    requests = original_audit_requests(requests)
    if value["script_response_sha256"] not in {catalog_script_sha256, catalog_script_response_sha256} or not any(
        entry["status"] == "ARCHIVED" and entry["resource_type"] == "script" and entry["sha256"] == value["script_response_sha256"]
        for entry in requests
    ):
        raise ValueError("Original-Produktbedienung benötigt das tatsächlich ausgeführte gesicherte Originalskript")
    targets, states = original_catalog_targets(page), value["states"]
    if not targets or not isinstance(states, list) or len(states) != len(targets):
        raise ValueError("Original-Produktbedienung hat nicht alle eigenen Kategorien vollständig erfasst")
    allowed = {(target["url"], target["response_sha256"], catalog_request_digest(target)) for target in targets}
    if any(
        entry["method"] == "POST"
        and entry["status"] == "ARCHIVED"
        and (entry["url"], entry["sha256"], entry.get("request_body_sha256")) not in allowed
        for entry in requests
    ):
        raise ValueError("Original-Produktbedienung enthält eine fremde archivierte Kategorieanforderung")
    previous = start
    for target, original, state in zip(targets, page["catalog_states"], states, strict=True):
        if not isinstance(state, dict) or set(state) != catalog_target_fields | {
            "at",
            "captured_at",
            "request_body_sha256",
            "texts",
            "links",
            "media",
        }:
            raise ValueError("Original-Produktzustand benötigt vollständige tatsächliche Bedienungsdaten")
        if any(state[key] != target[key] for key in catalog_target_fields) or state["request_body_sha256"] != catalog_request_digest(target):
            raise ValueError("Original-Produktzustand gehört zu einer anderen Kategorie oder Antwort")
        if any(type(state[key]) is not int for key in ["at", "captured_at"]) or not previous <= state["at"] <= state["captured_at"] <= end:
            raise ValueError("Original-Produktzustand gehört nicht zur tatsächlichen geordneten Auftragslaufzeit")
        if not any(
            entry["url"] == target["url"]
            and entry["method"] == "POST"
            and entry["resource_type"] == "xhr"
            and entry["status"] == "ARCHIVED"
            and entry["sha256"] == target["response_sha256"]
            and entry.get("request_body_sha256") == state["request_body_sha256"]
            for entry in requests
        ):
            raise ValueError("Original-Produktzustand benötigt seine exakt gebundene archivierte Kategorieantwort")
        validate_catalog_document(state, original, requests)
        previous = state["captured_at"]
    return value


def refresh_catalog_observation_pages(state, source):
    outdated = [
        str(index)
        for index, page in enumerate(source["pages"])
        if catalog_controls(page) and str(index) in state["pages"] and state["pages"][str(index)].get("catalog_policy") != catalog_observation_policy
    ]
    for key in outdated:
        state["pages"].pop(key)
        state["attempts"].pop(key, None)
    if outdated:
        state.pop("complete", None)
        state.pop("original_inventory_approved", None)
    return outdated
