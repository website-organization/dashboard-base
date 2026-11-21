from collections import defaultdict
from itertools import groupby


def link_containers(elements, index):
    result = []
    while type(parent := elements[index].get("parent")) is int and 0 <= parent < index:
        if elements[parent].get("tag") in {"article", "div", "li", "section"}:
            result.append(parent)
        index = parent
    return result


def linked_text_groups(page):
    elements = page.get("interactive_elements", [])
    links = [(i, element) for i, element in enumerate(elements) if element.get("tag") == "a"]
    if not links:
        return []
    positions = defaultdict(list)
    for index, value in enumerate(page["text"]):
        positions[value].append(index)
    groups, offset = [], 0
    for target, group in groupby(links, lambda entry: entry[1].get("attributes", {}).get("href")):
        run = list(group)
        start = offset
        offset += len(run)
        if not target or target.startswith(("#", "javascript:")) or len(run) < 3:
            continue
        labels = [element["text"] for _, element in run if element.get("text")]
        if len(labels) < 2:
            continue
        last = set(link_containers(elements, run[-1][0]))
        parent = next((node for node in link_containers(elements, run[0][0]) if node in last), None)
        if parent is None or any(parent in link_containers(elements, links[i][0]) for i in (start - 1, offset) if 0 <= i < len(links)):
            continue
        matches = [i for i in positions[labels[0]] if page["text"][i : i + len(labels)] == labels]
        if len(matches) == 1:
            groups.append([matches[0], matches[0] + len(labels)])
    return groups
