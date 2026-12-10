from collections import defaultdict

from app.source_function_inventory import inventory_digest


def include_rendered_forms(source, catalogue, projection):
    covered = defaultdict(set)
    items = {entry["id"]: entry for entry in catalogue["items"]}
    forms = {index: {inventory_digest(form) for form in page.get("forms", [])} for index, page in enumerate(source["pages"])}
    for item in catalogue["items"]:
        if item["kind"] != "FORM":
            continue
        for origin in item["origins"]:
            if origin.get("collection") != "rendered" or origin.get("field") != "forms":
                continue
            index = origin["page"]
            covered[index].update((origin["width"], position) for position in origin.get("controls", []))
            digest = inventory_digest(item["source"])
            if digest not in forms[index]:
                forms[index].add(digest)
                projection["values"][item["id"]] = {"kind": "FORM", "source": item["source"]}
                projection["pages"][str(index)].setdefault("forms", []).append(item["id"])
    projection["issues"] = [
        issue
        for issue in projection["issues"]
        if not any(
            origin.get("collection") == "rendered" and (origin.get("width"), origin.get("position")) in covered[issue["page"]]
            for origin in items.get(issue.get("id"), {}).get("origins", [])
            if origin.get("page") == issue["page"]
        )
    ]
    return projection
