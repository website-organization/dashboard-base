from urllib.parse import urldefrag

from app.source_booklet_replay import booklet_binding
from app.source_function_inventory import inventory_digest
from app.source_model_labels import label_instructions
from app.source_page_records import bind_page_records


def merge_document_group(states, field, collection):
    result = {}
    for state in states:
        for key, entry in state.get(field, {}).get(collection, {}).items():
            previous = result.get(key)
            if previous is not None and previous != entry:
                raise ValueError("Unterseiten besitzen widersprüchliche Dokumentstände: " + key)
            result[key] = entry
    return result


def merge_page_documents(progress, states):
    digest = inventory_digest(progress.state["source"])
    number = progress.state.get("pipeline", {}).get("round", 0)
    bindings, values = [], {}
    documents = merge_document_group(states, "linked_booklets", "documents")
    internal = {urldefrag(url)[0] for page in progress.state["source"]["pages"] for url in [page["url"], *page.get("aliases", [])]}
    documents = {url: document for url, document in documents.items() if url not in internal}
    if documents:
        identity = inventory_digest({"linked_booklets": 1, "source": digest, "urls": sorted(documents)})
        resources = merge_document_group(states, "linked_booklets", "resources")
        values["linked_booklets"] = {"archive_identity": identity, "documents": documents, "resources": resources, "pipeline_round": number}
        targets = {url: doc for url, doc in documents.items() if doc.get("status") == "FLIP_PDF" and doc.get("pages")}
        scope = inventory_digest({url: booklet_binding(doc, values["linked_booklets"]) for url, doc in targets.items()})
        values["linked_booklet_browser"] = {
            "source_sha256": scope,
            "pages": merge_document_group(states, "linked_booklet_browser", "pages"),
            "unavailable": merge_document_group(states, "linked_booklet_browser", "unavailable"),
            "current": None,
            "pipeline_round": number,
        }
        for state in states:
            if old := state.get("linked_booklets", {}).get("archive_identity"):
                bindings.append((old, identity, None))
    documents = merge_document_group(states, "linked_model_documents", "documents")
    if documents:
        identity = inventory_digest({"linked_model_documents": 1, "source_sha256": digest, "urls": sorted(documents)})
        assets = inventory_digest({"original_viewers": identity, "model_assets": 1})
        values["linked_model_documents"] = {"archive_identity": identity, "documents": documents, "pipeline_round": number}
        values["linked_model_assets"] = {"archive_identity": assets, "resources": merge_document_group(states, "linked_model_assets", "resources")}
        policy = inventory_digest({"archive": assets, "instructions": label_instructions, "policy": 1})
        values["linked_model_labels"] = {"policy": policy, "textures": merge_document_group(states, "linked_model_labels", "textures")}
        values["linked_model_browser"] = {
            "documents": identity,
            "pages": merge_document_group(states, "linked_model_browser", "pages"),
            "unavailable": merge_document_group(states, "linked_model_browser", "unavailable"),
            "current": None,
            "pipeline_round": number,
        }
        for state in states:
            for name, new in (("linked_model_documents", identity), ("linked_model_assets", assets)):
                if old := state.get(name, {}).get("archive_identity"):
                    bindings.append((old, new, None))
    bind_page_records(progress.build_id, bindings)
    progress.save("SOURCE_RESOURCES", **values)
