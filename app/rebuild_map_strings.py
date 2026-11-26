from collections import Counter

from app.assessment_document_bundle import document_json

reference_key = "same_original_text"
protected_fields = {"id", "position", "kind", "instructions"}
minimum_map_request = 950000
minimum_general_page_request = 240000


def compact_map_group_kinds(original):
    groups = original["groups"]
    if not groups or any(item.get("kind") != group["kind"] for group in groups for item in group["items"]):
        return original
    projected = [{**group, "items": [{key: value for key, value in item.items() if key != "kind"} for item in group["items"]]} for group in groups]
    if [{**group, "items": [{**item, "kind": group["kind"]} for item in group["items"]]} for group in projected] != groups:
        raise ValueError("Verdichtete Kartenposition ändert ihre ursprüngliche Gruppe")
    return {
        **original,
        "groups": projected,
        "group_item_kind_format": "Jede Position in groups[].items besitzt dieselbe kind wie ihre umgebende Gruppe.",
    }


def repeated_text_counts(value):
    counts = Counter()

    def visit(node):
        if isinstance(node, dict):
            if reference_key in node:
                raise ValueError("Originalwert verwendet ein reserviertes Nachbau-Verweisfeld")
            for key, item in node.items():
                if key not in protected_fields:
                    visit(item)
        elif isinstance(node, list):
            for item in node:
                visit(item)
        elif isinstance(node, str) and len(node) > 25:
            counts[node] += 1

    visit(value)
    return counts


def map_evidence_string_tree(node, positions, texts=()):
    if isinstance(node, dict):
        if texts and set(node) == {reference_key}:
            index = node[reference_key]
            if type(index) is not int or not 0 <= index < len(texts):
                raise ValueError("Originaltextverweis gehört nicht zu seiner vollständigen Tabelle")
            return texts[index]
        return {key: value if key in protected_fields else map_evidence_string_tree(value, positions, texts) for key, value in node.items()}
    if isinstance(node, list):
        return [map_evidence_string_tree(value, positions, texts) for value in node]
    if isinstance(node, str) and node in positions:
        return {reference_key: positions[node]}
    return node


def compact_map_evidence_strings(original, *, general_page=False):
    map_evidence = bool(original.get("original_map_menus"))
    if not (map_evidence or general_page) or "same_original_texts" in original:
        return original
    original_size = len(document_json(original))
    minimum = minimum_map_request if map_evidence else minimum_general_page_request
    if original_size < minimum:
        return original
    if map_evidence:
        original = compact_map_group_kinds(original)
    estimated_cost = len(document_json({reference_key: 999}))
    try:
        counts = repeated_text_counts(original)
    except ValueError:
        return original
    ranked = [((count - 1) * len(document_json(text)) - count * estimated_cost, text) for text, count in counts.items() if count > 1]
    values = [value for savings, value in sorted(ranked, reverse=True)[:1000] if savings > 0]
    if not values:
        return original
    position = {value: index for index, value in enumerate(values)}
    compact = map_evidence_string_tree(original, position)
    if map_evidence_string_tree(compact, {}, values) != original:
        raise ValueError("Verdichtete Kartenbelege erhalten nicht jeden ursprünglichen Textwert")
    result = {
        **compact,
        "same_original_texts": values,
        "original_text_reference_format": (
            "Jedes Objekt mit ausschließlich same_original_text verweist auf einen vollständigen unveränderten Zeichenkettenwert in "
            "same_original_texts, nullbasiert. Löse diese Verweise an jeder Position bei der Auswertung auf. "
            "Die Referenz ändert weder Herkunft noch Zieladresse, Quellcode oder Bedeutung. In Antworten alle Werte wörtlich verwenden."
        ),
    }
    return result if len(document_json(result)) < original_size else original
