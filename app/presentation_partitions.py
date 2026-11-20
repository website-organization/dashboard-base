from app.source_function_inventory import inventory_digest

image_partition_instructions = (
    "image_partition kennzeichnet einen vollständig gebundenen überlappenden Bildausschnitt derselben Zielseite. "
    "Bewerte sämtliche hier angehängten Zielabschnitte; die übrigen Abschnitte werden getrennt mit demselben Original und Plan geprüft. "
    "Verlange außerhalb dieses Ausschnitts liegende Seitenteile hier nicht erneut. Alle Teilprüfungen müssen bestehen. "
    "Nenne Befunde mit Zielpfad und ursprünglicher Abschnittsnummer: first_tile ist nullbasiert."
)


def presentation_image_ranges(images):
    if len(images) < 2:
        raise ValueError("Darstellungsprüfung benötigt Original und mindestens einen Zielabschnitt")
    original, targets = len(images[0]), images[1:]
    result, start = [], 0
    while start < len(targets):
        end, size = start, original
        while end < min(start + 7, len(targets)) and size + len(targets[end]) <= 8 * 1024 * 1024:
            size += len(targets[end])
            end += 1
        if end == start or end == start + 1 and end < len(targets):
            raise ValueError("Darstellungsbilder passen nicht vollständig mit einem überlappenden Nachbarabschnitt in die Prüfeingabe")
        result.append((start, end))
        if end == len(targets):
            break
        start = end - 1
    return result


def presentation_partition_context(context, start, end):
    target = context["target"]
    return {
        **context,
        "target": {**target, "tiles": target["tiles"][start:end]},
        "image_partition": {
            "policy": 1,
            "full_target_sha256": inventory_digest(target),
            "first_tile": start,
            "end_tile": end,
            "total_tiles": len(target["tiles"]),
        },
    }


def combined_presentation_assessment(parts, criteria):
    assessments = [entry["review"]["assessment"] for entry in parts]
    findings = list(dict.fromkeys(finding for value in assessments for finding in value["findings"]))
    return {
        **{name: all(value[name] for value in assessments) for name in criteria},
        "uncertain": any(value["uncertain"] for value in assessments),
        "findings": findings[:12],
    }


def validate_presentation_partitions(context, decision, validate, criteria):
    parts = decision.get("partitions")
    tiles = context["target"]["tiles"]
    if parts is None:
        if set(decision) != {"input_sha256", "assessment_sha256", "assessment"} or len(tiles) > 7:
            raise ValueError("Vollständige gebundene Bildteilprüfungen fehlen")
        return
    if set(decision) != {"input_sha256", "assessment_sha256", "assessment", "partitions"}:
        raise ValueError("Gebundene Bildteilprüfung enthält fremde Angaben")
    if not isinstance(parts, list) or not 2 <= len(parts) <= len(tiles):
        raise ValueError("Darstellungsprüfung benötigt sämtliche überlappenden Teilnachweise")
    previous = 1
    for index, part in enumerate(parts):
        if not isinstance(part, dict) or set(part) != {"first_tile", "end_tile", "review"}:
            raise ValueError("Bildteilprüfung besitzt keine eindeutigen eigenen Grenzen")
        start, end = part["first_tile"], part["end_tile"]
        if type(start) is not int or type(end) is not int or start != previous - 1 or not start < end <= min(start + 7, len(tiles)):
            raise ValueError("Bildteilprüfungen enthalten Lücken, fremde Abschnitte oder eine fehlende Überlappung")
        if index < len(parts) - 1 and end - start < 2:
            raise ValueError("Bildteilprüfung schreitet nicht durch sämtliche Zielabschnitte fort")
        own, review = presentation_partition_context(context, start, end), part["review"]
        if not isinstance(review, dict) or set(review) != {"input_sha256", "assessment_sha256", "assessment"}:
            raise ValueError("Unabhängiger eigener Bildteilnachweis fehlt")
        if review["input_sha256"] != inventory_digest(own) or review["assessment_sha256"] != inventory_digest(review["assessment"]):
            raise ValueError("Bildteilnachweis gehört nicht zu seinen tatsächlichen Original- und Zielabschnitten")
        validate(review["assessment"])
        previous = end
    if previous != len(tiles) or decision["assessment"] != combined_presentation_assessment(parts, criteria):
        raise ValueError("Visuelle Gesamtprüfung bewahrt nicht die vollständige Abdeckung und sämtliche negativen Teilbewertungen")
