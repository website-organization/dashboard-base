import hashlib
from collections import defaultdict
from email.message import Message

from app.build_artifact_records import artifact_records
from app.source_scripts import script_text
from app.website_mapping_control_context import rendered_control_context, rendered_control_index


def matching_links(item, pages, links):
    result = {}
    for origin in item["origins"]:
        index = origin["page"]
        if index is None:
            continue
        nearby = [item["source"]]
        if origin["collection"] == "source" and origin.get("field") == "text":
            position, texts = origin["position"], pages[index]["text"]
            nearby.extend(texts[max(0, position - 1) : position + 2])
        own, context = [" ".join(str(value).casefold().split()) for value in (item["source"], " ".join(nearby))]
        for link in links[index]:
            label = " ".join(link["source"].get("text", "").casefold().split())
            if len(label) >= 3 and label in context:
                result[link["id"]] = {**link, "association": "MATCHED_TEXT" if label in own else "ADJACENT_ORIGINAL_TEXT"}
    return list(result.values())


def mapping_evidence(progress, catalogue):
    pages = progress.state["source"]["pages"]
    links, related_positions = defaultdict(list), defaultdict(list)
    for item in catalogue["items"]:
        if item["kind"] == "LINK":
            for index in {origin["page"] for origin in item["origins"] if origin["page"] is not None}:
                links[index].append(item)
        if item["kind"] in {"LINK", "MEDIA", "RENDERED_MEDIA", "DOCUMENT"} and isinstance(item["source"], dict) and item["source"].get("url"):
            related_positions[item["source"]["url"]].append(item)
    archived = {item["source"]["resource_key"]: item["source"] for item in catalogue["items"] if item["kind"] == "ARCHIVED_RESPONSE"}
    rows = artifact_records("resources", progress.build_id, source_sha256=catalogue["source_sha256"])
    scripts = {row.url: row for row in rows}
    views = rendered_control_index(catalogue["items"])
    decoded, result = {}, []
    for item in catalogue["items"]:
        evidence = {}
        if item["kind"] == "RENDERED_CONTROL" and (contexts := rendered_control_context(item, pages, views)):
            evidence["control_context"] = contexts
        if item["kind"] in {"ARCHIVED_RESPONSE", "RESOURCE"}:
            evidence["scope"] = "TECHNICAL_PROVENANCE"
            evidence["related_positions"] = related_positions.get(item["source"].get("url"), [])
        if item["kind"] == "TEXT" and (related := matching_links(item, pages, links)):
            evidence["related_links"] = related
        if item["kind"] == "SCRIPT" and not item["source"].get("text") and item["source"].get("url") in scripts:
            row = scripts[item["source"]["url"]]
            if row.url not in decoded:
                expected = archived.get(row.resource_key)
                if not expected or any(expected[key] != getattr(row, key) for key in ("url", "final_url", "sha256", "size", "content_type")):
                    raise ValueError("Mapping-Skriptnachweis gehört nicht zum gesicherten Erfassungskatalog")
                content = row.content
                if len(content) != row.size or hashlib.sha256(content).hexdigest() != row.sha256:
                    raise ValueError("Mapping-Skriptnachweis stimmt nicht mit der gesicherten Originaldatei überein")
                headers = Message()
                headers["Content-Type"] = row.content_type
                decoded[row.url] = {**expected, "text": script_text(content, headers)}
            evidence["archived_script"] = decoded[row.url]
        result.append({**item, "mapping_evidence": evidence} if evidence else item)
    return result
