from html import unescape

from app.source_text_normalization import normalized_text

navigation_restoration = (
    "Auf dem Einstieg und jeder Fortsetzungsseite muss die Navigation nach Browser-Zurück und Vorwärts weiter bedienbar sein. "
    "Bei pagehide mit persisted=true bleiben Menü, Ereignisbehandlung, Sprachziele und Aktivmarkierung erhalten, "
    "oder pageshow stellt sie vollständig wieder her. Den Rückgabewert von mount nur beim tatsächlichen Abbau aufrufen. "
    "Ein statischer Dokumenteinstieg benötigt keinen pagehide-Aufräumhandler. Prüfe Untermenüs und Tastaturfokus nach der Rückkehr."
)


def navigation_restoration_hints(context):
    bindings = context.get("prepared_materials", {}).get("interactions", [])
    return {"navigation_restoration": navigation_restoration} if any(binding.get("kind") == "NAVIGATION" for binding in bindings) else {}


def navigation_mounts(bindings, page_index):
    return sorted({row["mount_selector"] for row in bindings if row.get("kind") == "NAVIGATION" and row["source_page"] == page_index})


def navigation_title_binding(bindings, page_index):
    for binding in bindings:
        if binding.get("kind") != "NAVIGATION" or binding["source_page"] != page_index:
            continue
        evidence = binding.get("original_evidence", {})
        original = evidence.get("original") or {}
        rows, columns = original.get("data"), original.get("idx", {})
        if not rows or not {"pid", "n"} <= columns.keys():
            continue
        root = rows[0]
        if root[columns["pid"]] != -1:
            continue
        title = unescape(root[columns["n"]]).strip()
        if title and len(title) <= 1000 and "<" not in title and ">" not in title:
            return {"text": title, "page": binding["page"], "mount": binding["mount_selector"], "script_sha256": evidence["script_sha256"]}
    return None


def bind_navigation_title(coverage, items, binding):
    if not binding:
        return
    title = normalized_text(binding["text"])
    identifiers = {
        item["id"]
        for item in items
        if item["kind"] == "TEXT" and normalized_text(item["source"]) == title and any(o["collection"] == "rendered" for o in item["origins"])
    }
    for row in coverage:
        if row["kind"] == "CONTAINED_TEXT" and row["original_position"] in identifiers:
            row.pop("normalized_range")
            row.update(kind="NAVIGATION_ROOT_TITLE", text_indices=[], navigation_title=binding)


def navigation_title_instructions(context):
    if any(row["kind"] == "NAVIGATION_ROOT_TITLE" for d in context.get("text_delivery", []) for row in d.get("position_coverage", [])):
        return (
            " NAVIGATION_ROOT_TITLE bindet den unabhängigen Original-Menütitel aus Knoten, Browsertext und Skript an die lokale Einstiegsseite. "
            "Zeige navigation_title.text in einem eigenständigen sichtbaren Element mit data-original-navigation-title vor dem angegebenen Mount. "
        )
    return ""
