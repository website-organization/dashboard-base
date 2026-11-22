from app.source_function_inventory import inventory_digest
from app.source_text_delivery_positions import delivery_text_position_coverage


def predecessor_navigation_titles(context, previous, current):
    if not isinstance(previous, dict) or previous.keys() != current.keys():
        return []
    if any(previous[key] != value for key, value in current.items() if key != "text_delivery"):
        return []
    delivery = context.get("text_delivery", [])
    if not isinstance(delivery, list) or not all(isinstance(entry, dict) and isinstance(entry.get("position_coverage"), list) for entry in delivery):
        return []
    items = {item["id"]: item for group in context["groups"] if group["kind"] == "TEXT" for item in group["items"]}
    prior, titles = [], []
    for entry in delivery:
        coverage = entry["position_coverage"]
        changed = [row for row in coverage if row["kind"] == "NAVIGATION_ROOT_TITLE"]
        if not changed:
            prior.append(entry)
            continue
        ordered = entry["ordered_positions"]
        identifiers = [row["original_position"] for row in [*ordered, *changed]]
        if any(identifier not in items for identifier in identifiers):
            return []
        page = {"text": [items[row["original_position"]]["source"] for row in ordered]}
        old_rows = delivery_text_position_coverage(page, ordered, [items[row["original_position"]] for row in changed])
        replacements = {row["original_position"]: row for row in old_rows}
        prior.append({**entry, "position_coverage": [replacements.get(row["original_position"], row) for row in coverage]})
        titles.extend(changed)
    return titles if titles and inventory_digest(prior) == previous["text_delivery"] else []


def apply_navigation_titles(plan, titles):
    decisions = {entry["id"]: entry for entry in plan["overrides"]}
    for row in titles:
        title = row["navigation_title"]
        identifier = row["original_position"]
        instruction = (
            f"Auf {title['page']} den Original-Menütitel {title['text']!r} als eigenes sichtbares Element mit "
            f"data-original-navigation-title unmittelbar vor {title['mount']} anzeigen."
        )
        if identifier in decisions:
            decisions[identifier]["implementation"] += " " + instruction
        else:
            decision = {
                "id": identifier,
                "action": "PRESERVE",
                "reason": "Der im Original gerenderte Menütitel gehört zur Navigation.",
                "implementation": instruction,
                "acceptance": ["Auf Desktop und Mobil ist der vollständige Originaltitel direkt vor der Navigation separat sichtbar."],
            }
            plan["overrides"].append(decision)
            decisions[identifier] = decision
