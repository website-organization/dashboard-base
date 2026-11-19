import re

from app.source_audit_requests import original_dependency_origins, original_request_address, runtime_resource_types
from app.source_function_inventory import inventory_digest
from app.source_scripts import script_origin


def original_runtime_positions(source, observations):
    if not isinstance(observations, list) or len(observations) > 2048:
        raise ValueError("Originalabhängigkeiten benötigen eine begrenzte vollständige Beobachtungsliste")
    digest = inventory_digest(source)
    seen = set()
    fields = {"page_index", "url", "resource_type", "audit_id", "manifest_sha256", "document_sha256", "source_sha256", "widths"}
    for entry in observations:
        if not isinstance(entry, dict) or set(entry) != fields:
            raise ValueError("Originalabhängigkeit benötigt ihren vollständigen Browser-Herkunftsnachweis")
        index = entry["page_index"]
        if type(index) is not int or not 0 <= index < len(source["pages"]):
            raise ValueError("Originalabhängigkeit gehört zu einer fremden Originalseite")
        page = source["pages"][index]
        if entry["source_sha256"] != digest or entry["document_sha256"] != page.get("document_sha256"):
            raise ValueError("Originalabhängigkeit gehört zu einem anderen Originalstand")
        for key, length in [("audit_id", 32), ("manifest_sha256", 64)]:
            if not isinstance(entry[key], str) or not re.fullmatch(r"[a-f0-9]{" + str(length) + "}", entry[key]):
                raise ValueError("Originalabhängigkeit besitzt keine eindeutige Browser- und Archivkennung")
        if not isinstance(entry["resource_type"], str) or entry["resource_type"] not in runtime_resource_types:
            raise ValueError("Originalabhängigkeit ist keine gelesene statische Browserdatei")
        if entry["widths"] not in [[1440], [390], [1440, 390]] or any(type(width) is not int for width in entry["widths"]):
            raise ValueError("Originalabhängigkeit besitzt keinen tatsächlichen Desktop- oder Mobilbezug")
        address = original_request_address(entry["url"])
        if script_origin(address) not in original_dependency_origins(page):
            raise ValueError("Originalabhängigkeit verlässt ihre ausdrücklich erfassten Originalursprünge")
        identity = index, address, entry["resource_type"]
        if identity in seen:
            raise ValueError("Originalabhängigkeit besitzt doppelte Browserzuordnungen")
        seen.add(identity)
        yield index, "browser_runtime", {key: value for key, value in entry.items() if key not in {"page_index", "url"}}, address
