import hashlib

from app.source_umap_document import umap_configuration, umap_layer


def umap_snapshot_records(source):
    result = {}
    for page in source["pages"]:
        for value in page.get("embedded_maps", []):
            records = [
                ("MAP", {key: value[key] for key in ["url", "response_sha256", "configuration"]}),
                *(("LAYER", {key: layer[key] for key in ["url", "response_sha256", "data"]}) for layer in value["layers"]),
            ]
            if "backup" in value:
                records.append(("BACKUP", value["backup"]))
            for kind, record in records:
                key = (record["url"], record["response_sha256"])
                if key in result and result[key] != (kind, record):
                    raise ValueError("Ursprüngliche eingebettete Karte besitzt widersprüchliche gesicherte Inhalte")
                result[key] = (kind, record)
    return result


def verify_umap_response(records, entry, content):
    key = (entry["url"], entry["sha256"])
    if key not in records:
        return None
    kind, expected = records[key]
    if entry["final_url"] != entry["url"]:
        raise ValueError("Ursprüngliche Kartenantwort stammt von einer anderen Quelladresse")
    if kind == "BACKUP":
        if expected["text"].encode("utf-8") != content or hashlib.sha256(content).hexdigest() != expected["response_sha256"]:
            raise ValueError("Ursprüngliche Kartensicherung weicht von den archivierten Downloadbytes ab")
        return key
    actual = umap_configuration(entry["url"], content) if kind == "MAP" else {"url": entry["url"], **umap_layer(content)}
    if actual != expected:
        raise ValueError("Ursprüngliche Karteninhalte stimmen nicht mit ihren unveränderten Antwortbytes überein")
    return key
