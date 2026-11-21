import re
from pathlib import PurePosixPath
from urllib.parse import urljoin

from app.rebuild_plan_protocol import validate_rebuild_plan
from app.source_function_inventory import inventory_digest


def map_strings(tree, replace):
    if isinstance(tree, dict):
        return {key: map_strings(value, replace) for key, value in tree.items()}
    if isinstance(tree, list):
        return [map_strings(value, replace) for value in tree]
    return replace(tree) if isinstance(tree, str) else tree


def form_variant(page):
    forms = page.get("forms", [])
    if len(forms) != 1 or forms[0].get("method", "").lower() != "post" or not page.get("language"):
        return None
    messages = [field["value"] for field in forms[0]["fields"] if field.get("type") == "textarea" and field.get("value")]
    if len(messages) != 1 or not isinstance(messages[0], str) or not messages[0].strip():
        return None
    if not forms[0].get("action") or not page.get("document_sha256"):
        return None
    message, action, url = messages[0], forms[0]["action"], page["url"]
    markers = {message: ["initial_value"], url: ["page_url"], page["document_sha256"]: ["document_hash"]}

    markers[" ".join(message.split())] = ["initial_value"]
    markers[action] = ["form_action"]
    for element in page.get("interactive_elements", []):
        relative = element.get("attributes", {}).get("action") if element.get("tag") == "form" else None
        if relative:
            try:
                if urljoin(url, relative) == action:
                    markers[relative] = ["form_action"]
            except ValueError:
                return None

    return {"shape": inventory_digest(map_strings(page, lambda value: markers.get(value, value))), "message": message, "url": url, "action": action}


def original_position_keys(context):
    return {
        (item["kind"], inventory_digest([{key: value for key, value in origin.items() if key != "page"} for origin in item["origins"]])): item["id"]
        for group in context["groups"]
        for item in group["items"]
    }


def form_plan_candidate(contexts, context):
    index = context["page_index"]
    if index is None or not (context.get("prepared_materials") or {}).get("preview_form_service"):
        return None

    def variant_at(page_index):
        if page_index not in contexts.form_variants:
            contexts.form_variants[page_index] = form_variant(contexts.review["source"]["pages"][page_index])
        return contexts.form_variants[page_index]

    target = variant_at(index)
    if not target:
        return None
    for other in contexts.verified_plans:
        if other is None or other == index:
            continue
        variant = variant_at(other)
        if variant and variant["shape"] == target["shape"]:
            original = contexts.page(other)
            record = contexts.verified_plans[other]
            if inventory_digest(original) != record["input_sha256"]:
                continue
            plan = bind_form_plan(record["plan"], original, context, variant, target)
            if plan is not None:
                return plan
    return None


def bind_form_plan(plan, original, context, variant, target):
    before, after = original_position_keys(original), original_position_keys(context)
    if before.keys() != after.keys() or len(before) != original["required_positions"] or len(after) != context["required_positions"]:
        return None
    if original["available_methods"] != context["available_methods"] or original["required_occurrences"] != context["required_occurrences"]:
        return None
    service = [item["prepared_materials"].get("preview_form_service", {}).get("forms", []) for item in (original, context)]
    if any(len(forms) != 1 for forms in service):
        return None
    old_path, new_path = (PurePosixPath(item["path"]).stem for item in (original, context))
    if len(old_path) < 4 or old_path == new_path:
        return None
    pairs = [(variant[key], target[key]) for key in ("message", "url", "action")]
    field, sep, product = variant["message"].rpartition(": ")
    new_field, _, new_product = target["message"].rpartition(": ")
    if sep and field == new_field and product and new_product:
        if len(product) < 3 or not any(letter.isalpha() for letter in product):
            return None
        pairs.append((product, new_product))
        flat_product, flat_message = " ".join(product.split()), " ".join(variant["message"].split())
        if flat_product != product:
            pairs.append((flat_product, " ".join(new_product.split())))
        if flat_message != variant["message"]:
            pairs.append((flat_message, " ".join(target["message"].split())))
    for key, old in before.items():
        if old != after[key]:
            if key[0] not in {"DOCUMENT", "FORM", "TEXT", "ELEMENT", "RENDERED_CONTROL", "RESOURCE"}:
                return None
            pairs.append((old, after[key]))
    pairs.extend([(old_path, new_path), (service[0][0]["action"], service[1][0]["action"])])
    if len(original["capabilities"]) != len(context["capabilities"]):
        return None
    for old, new in zip(original["capabilities"], context["capabilities"], strict=True):
        if old["kind"] != new["kind"] or old["id"].partition(":")[2] != new["id"].partition(":")[2]:
            return None
        pairs.append((old["id"], new["id"]))
    replacements = {old: new for old, new in pairs if old != new}
    if any(not old or replacements.get(old, new) != new for old, new in pairs):
        return None
    whole_words = {old_path, product}
    ordered = sorted(replacements, key=len, reverse=True)
    alternatives = [r"(?<![\w-])" + re.escape(old) + r"(?!\w)" if old in whole_words else re.escape(old) for old in ordered]
    pattern = re.compile("|".join(alternatives))
    candidate = map_strings(plan, lambda text: pattern.sub(lambda hit: replacements[hit[0]], text))
    candidate["page_index"] = context["page_index"]
    try:
        return validate_rebuild_plan(candidate, context)["plan"]
    except (ValueError, KeyError, TypeError):
        return None
