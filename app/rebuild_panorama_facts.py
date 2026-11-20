import re

transition_claim = re.compile(
    r"\b([0-9]+)\s+(?:(?:gerichtet\w*|directed)\s+)?(?:(?:Hotspot|Szenen|scene)[- ]*)?(?:Übergäng\w*|Übergang|transitions?)\b",
    re.IGNORECASE,
)


def original_panorama_facts(source, routes, page_index, related):
    indices = {page_index} if page_index is not None else set(range(len(source["pages"])))
    indices.update(entry["page_index"] for entry in related if entry["embedded"])
    facts = []
    for index in sorted(indices):
        page = source["pages"][index]
        for position, tour in enumerate(page.get("panoramas", [])):
            scenes = tour["scenes"]
            facts.append(
                {
                    "id": f"p{index}:panorama{position}",
                    "source_page": index,
                    "path": routes[page["url"]],
                    "scenes": len(scenes),
                    "cube_faces": sum(len(scene["faces"]) for scene in scenes),
                    "directed_scene_transitions": sum(hotspot.get("scene") is not None for scene in scenes for hotspot in scene.get("hotspots", [])),
                }
            )
    return facts if any(entry["directed_scene_transitions"] for entry in facts) else []


def validate_transition_claims(texts, facts):
    if not facts:
        return
    counts = {entry["directed_scene_transitions"] for entry in facts}
    counts.add(sum(entry["directed_scene_transitions"] for entry in facts))
    for text in texts:
        for claim in transition_claim.finditer(text):
            if int(claim[1]) not in counts:
                expected = ", ".join(map(str, sorted(counts)))
                raise ValueError(f"Nachbauplan nennt {claim[0]}, aber der gesicherte gerichtete Panorama-Graph belegt nur: {expected}")


def validate_panorama_plan_facts(plan, context):
    facts = context.get("panorama_facts", [])
    validate_transition_claims([plan["overview"], plan["layout"], *plan["improvements"]], facts)
    sources = {entry["id"]: entry for entry in context["capabilities"]}
    for capability in plan["capabilities"]:
        original = sources[capability["id"]]
        own = [entry for entry in facts if entry["id"] == capability["id"]]
        embedded = original["source"].get("embedded_path")
        own.extend(entry for entry in facts if entry["path"] == embedded)
        validate_transition_claims([capability["reason"], capability["implementation"], *capability["acceptance"]], own)
