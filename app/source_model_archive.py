import hashlib
from tempfile import TemporaryDirectory

from app.build_artifact_records import artifact_records
from app.source_browser_round import original_resource_round
from app.source_capture_archive import capture_count_limit
from app.source_function_inventory import inventory_digest
from app.source_model_geometry import model_asset_addresses
from app.source_model_labels import model_prints_to_check, model_viewer_evidence_binding, printed_model_evidence
from app.source_model_viewers import document_model_facts, linked_model_viewers
from app.source_resource_process import collect_public_resources
from app.source_resource_storage import store_original_resource_batch


def archived_viewer_facts(build_id, identity, urls):
    facts = {}
    for row in [
        row for row in artifact_records("resources", build_id) if (row.build_id == build_id) and (row.source_sha256 == identity) and (row.url in urls)
    ]:
        if len(row.content) != row.size or hashlib.sha256(row.content).hexdigest() != row.sha256:
            raise ValueError("Gesichertes 3D-Originaldokument stimmt nicht mit seinen Archivbytes überein")
        if row.url in facts:
            raise ValueError("Mehrdeutige 3D-Originaldokumente im selben Auftragsstand")
        try:
            details = document_model_facts(row.content, row.content_type, row.final_url)
        except (LookupError, UnicodeError, RecursionError):
            details = {"status": "UNREADABLE_DOCUMENT"}
        facts[row.url] = {"final_url": row.final_url, "document_sha256": row.sha256, "bytes": row.size, **details}
    return facts


def prepare_model_viewer_documents(progress, directory):
    pages = progress.state["source"]["pages"]
    addresses = sorted({url for page in pages for url in linked_model_viewers(page)})
    if not addresses:
        return
    if len(addresses) > capture_count_limit:
        raise ValueError("Die verlinkten 3D-Ansichten überschreiten die Anzahl sicherbarer Originaldateien")
    identity = inventory_digest({"linked_model_documents": 1, "source_sha256": inventory_digest(progress.state["source"]), "urls": addresses})
    prior = progress.state.get("linked_model_documents", {})
    if prior.get("archive_identity") != identity:
        prior = {}
    prior = original_resource_round({**prior, "resources": prior.get("documents", {})}, progress.state)
    facts = archived_viewer_facts(progress.build_id, identity, addresses)
    if prior.get("archive_identity") == identity:
        for url, old in prior["resources"].items():
            if url not in addresses:
                raise ValueError("Gesicherter 3D-Befund gehört nicht zu den erfassten Linkzielen")
            if old.get("status") == "UNAVAILABLE":
                facts.setdefault(url, old)
            elif old.get("document_sha256") != facts.get(url, {}).get("document_sha256"):
                raise ValueError("Gesichertes 3D-Originaldokument fehlt oder wurde ausgetauscht")
    current = {"archive_identity": identity, "pipeline_round": progress.state.get("pipeline", {}).get("round", 0), "documents": facts}
    if prior.get("failed_resource_rounds"):
        current["failed_resource_rounds"] = prior["failed_resource_rounds"]
    pending = [url for url in addresses if url not in facts]
    for start in range(0, len(pending), 16):
        batch = pending[start : start + 16]
        progress.verify()
        with TemporaryDirectory(prefix="original-model-viewers-", dir=directory) as archive:
            results = collect_public_resources(batch, archive)
            captured = {entry["url"]: entry for entry in results if entry["status"] == "CAPTURED"}
            progress.verify(lock=True)
            if captured:
                store_original_resource_batch(progress.build_id, identity, archive, captured)
                facts.update(archived_viewer_facts(progress.build_id, identity, list(captured)))
            facts.update({entry["url"]: entry for entry in results if entry["status"] == "UNAVAILABLE"})
            if not set(batch) <= facts.keys():
                raise ValueError("Verlinkte 3D-Originaldokumente wurden nicht vollständig gebunden")
            progress.save("SOURCE_RESOURCES", linked_model_documents={**current, "documents": dict(facts)})
    current["documents"] = facts
    if current != progress.state.get("linked_model_documents"):
        progress.save("SOURCE_RESOURCES", linked_model_documents=current)


def include_model_viewer_evidence(context, review, page):
    if not page or not (links := linked_model_viewers(page)):
        return
    documents = review.get("linked_model_documents", {}).get("documents", {})
    missing = []
    evidence = []
    for address, labels in links.items():
        document = documents.get(address, {"status": "MISSING_DOCUMENT"})
        assets = review.get("linked_model_assets", {}).get("resources", {})
        models = [{"url": url, **assets.get(url, {"status": "MISSING_MODEL"})} for url in model_asset_addresses(document)]
        expected = document.get("model_information", {}).get("name")
        printed = printed_model_evidence(models, review, expected)
        detail = {"url": address, "original_labels": labels, **document, "model_assets": models, "printed_identification": printed}
        browser = review.get("linked_model_browser", {})
        same_archive = browser.get("documents") == review.get("linked_model_documents", {}).get("archive_identity")
        receipt = browser.get("pages", {}).get(address) if same_archive else None
        hashes = {model["url"]: model.get("sha256") for model in models}
        if (
            receipt
            and receipt.get("capture_scope") == "FUNCTION_INTENT"
            and receipt.get("binding") == model_viewer_evidence_binding(document, hashes, printed)
        ):
            detail["function_intent"] = receipt
            detail["execution_verified"] = False
        elif receipt and document.get("document_sha256") and receipt.get("binding") == model_viewer_evidence_binding(document, hashes, printed):
            views = receipt["model_responses"]
            detail["browser_observations"] = views
            if receipt.get("visible_labels"):
                detail["visible_model_markings"] = receipt["visible_labels"]
            if receipt.get("failure"):
                detail["browser_failure"] = receipt["failure"]
            detail["browser_interaction_verified"] = [v["width"] for v in views] == [1440, 390] and all(
                v["models_loaded"] and v["controls_confirmed"] for v in views
            )
        evidence.append(detail)
        status = document["status"]
        size = document.get("declared_bytes")
        size_mismatch = status == "ACTIVE_MODEL_DECLARED" and (len(models) != 1 or size is not None and models[0].get("bytes") != size)
        unsupported = status == "MODEL_VIEWER_ELEMENT" and {item["src"] for item in document["models"]} != {m["url"] for m in models}
        if unsupported or size_mismatch or not models or any(m["status"] != "GLB_INSPECTED" for m in models):
            missing.append(address)
        elif not detail.get("browser_interaction_verified") and not detail.get("function_intent"):
            detail["pending_browser_evidence"] = "Die Bedienung der Originalansicht ist auf Desktop und Mobil noch nicht vollständig belegt."
            missing.append(address)
    context["linked_model_viewers"] = evidence
    context["linked_model_acceptance"] = (
        "Binde jedes verlinkte Produkt, seine Sprachfassung und seine technischen Angaben an die richtige Darstellung. "
        "Prüfe die tatsächliche sichtbare Modellkennzeichnung gegen die Produktangabe. Dokumentiere abweichende Originalbeschriftungen. "
        "Bei abweichender Zielsprache plane eine verständliche Führung in der Seitensprache mit eindeutig gekennzeichnetem Sprachwechsel. "
        "Ein Datei- oder Geometrienachweis belegt noch keine Bedienung. Drehung, Zoom und relevante Informationen am Modell "
        "auf Desktop und Mobil separat nachweisen. Offene Besucheraufgaben im Auftrag benennen."
    )
    if any(model_prints_to_check(entry["printed_identification"]) for entry in evidence):
        context["visible_model_marking_policy"] = 1
        context["linked_model_acceptance"] += (
            " confirmed_prints dokumentiert Aufdrucke in den Original-Texturdateien. Für den Besucherhinweis zählen die am gerenderten "
            "Modell tatsächlich lesbaren Bezeichnungen unter visible_model_markings. Zitiere diese unverändert in einem Hinweis in Seitensprache. "
            "Ordne andere Texturaufschriften ihrem technischen Nachweis zu. "
            "Ohne sichtbaren Beleg darfst du sie nicht als sichtbaren Aufdruck ausgeben."
        )
    if missing:
        context["missing_source_information"]["linked_model_viewers"] = missing
    if review.get("source_intent_policy") == 1:
        context["linked_model_acceptance"] = (
            "Binde jedes Produkt, seine Sprachfassung und seine Angaben an die gesicherten zugehörigen Modelldateien. "
            "Die Viewer-Konfiguration belegt die beabsichtigte Anzeige, Drehung und Vergrößerung. "
            "Ein Ausführungsnachweis des Originals ist nicht erforderlich. Erhalte belegte Modellkennzeichnungen und dokumentiere Widersprüche. "
            "Behaupte keine erfolgreiche Originalbedienung und erfinde keine fehlenden Produktinformationen."
        )
