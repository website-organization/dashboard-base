def embedded_graph(contexts):
    routes = {contexts.routes[page["url"]]: index for index, page in enumerate(contexts.source["pages"])}
    return {
        page["source_page"]: {
            routes[entry["source"]["embedded_path"]] for entry in page["capabilities"] if entry["source"].get("embedded_path") in routes
        }
        for page in contexts.inventory["pages"]
    }


def cyclic_embedded_pages(contexts, page_index):
    graph = embedded_graph(contexts)
    result = set()
    for child in graph.get(page_index, set()):
        pending, seen = [child], set()
        while pending:
            current = pending.pop()
            if current == page_index:
                result.add(child)
                break
            if current not in seen:
                seen.add(current)
                pending.extend(graph.get(current, set()))
    return result


def cycle_replacements(contexts, page_index):
    return [
        {
            "source_page": index,
            "path": contexts.routes[contexts.source["pages"][index]["url"]],
            "original": contexts.source["pages"][index],
            "reason": "Rekursive Originaleinbettung benötigt eine endliche gleichwertige Besucherführung",
            "method": "STATIC_NATIVE",
            "requirement": "Plane eine erreichbare lokale Ansicht oder Navigation statt rekursiver Frames. "
            "Erhalte alle Informationen und Besucheraufgaben und dokumentiere Ersatz, Begründung und konkrete Abnahme.",
        }
        for index in sorted(cyclic_embedded_pages(contexts, page_index))
    ]


def cycle_planning_instructions(context):
    if not context.get("cycle_replacements"):
        return ""
    return (
        " cycle_replacements dokumentiert rekursive Originaleinbettungen mit vollständigem Originalinhalt. "
        "Plane STATIC_NATIVE als endliche lokale Ansicht oder beschriftete Navigation statt rekursiver Frames. "
        "Dokumentiere die gleichwertigen Besucheraufgaben, Inhalte, Begründung und konkrete Desktop-/Mobilabnahme. "
    )


def scoped_dependency_cycles(contexts, page_index, original, functions):
    from app.rebuild_plan_dependencies import related_original_pages

    replacements = cycle_replacements(contexts, page_index) if original is not None else []
    paths = {entry["path"] for entry in replacements}
    functions = [{**entry, "source": {**entry["source"], "cyclic_embedding": entry["source"].get("embedded_path") in paths}} for entry in functions]
    related = related_original_pages(contexts, original)
    for entry in related:
        entry["cyclic_embedding"] = entry["path"] in paths
    return replacements, functions, related
