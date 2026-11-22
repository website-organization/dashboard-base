from collections import defaultdict

from app.source_text_normalization import normalized_text


def contact_text_groups(page):
    elements = page.get("interactive_elements", [])
    contacts = [
        entry
        for entry in elements
        if entry.get("tag") == "a" and (entry.get("attributes", {}).get("href") or "").lower().startswith(("tel:", "mailto:"))
    ]
    if not contacts:
        return []
    values = [normalized_text(value) for value in page["text"]]
    indices = defaultdict(list)
    for i, value in enumerate(values):
        indices[value].append(i)
    groups = set()
    for entry in contacts:
        parent = entry.get("parent")
        if type(parent) is not int or not 0 <= parent < len(elements):
            continue
        container = elements[parent]
        if container.get("tag") not in {"address", "div", "aside", "section", "p", "footer"}:
            continue
        own_text = normalized_text(container.get("text", ""))
        if not own_text:
            continue
        bounds = []
        for end in indices[normalized_text(entry.get("text", ""))]:
            prefix = ""
            for start in range(end - 1, -1, -1):
                prefix = (values[start] + " " + prefix).rstrip()
                if len(prefix) > len(own_text):
                    break
                if own_text == prefix or own_text.startswith(prefix + " "):
                    bounds.append((start, end + 1))
        if len(bounds) == 1:
            groups.add(bounds[0])
    return sorted(groups)
