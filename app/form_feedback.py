import json
from collections import defaultdict, deque

field_attributes = (
    "name",
    "type",
    "required",
    "disabled",
    "value",
    "checked",
    "min",
    "max",
    "step",
    "pattern",
    "minlength",
    "maxlength",
    "accept",
    "size",
    "options",
    "multiple",
)


def form_contract(form):
    fields = [
        {**field, "value": field["value"].replace("\r\n", "\n").replace("\r", "\n")}
        if field.get("type") == "textarea" and isinstance(field.get("value"), str)
        else field
        for field in form["fields"]
    ]
    return {
        "action": form["action"],
        "method": form["method"],
        "enctype": form.get("enctype", "application/x-www-form-urlencoded"),
        "requires_session": form.get("requires_session", False),
        "fields": fields,
    }


def unmatched_fields(expected, actual):
    available = defaultdict(deque)
    for index, field in enumerate(actual):
        available[json.dumps(field, sort_keys=True)].append(index)
    missing, matched = [], set()
    for index, field in enumerate(expected):
        matches = available.get(json.dumps(field, sort_keys=True))
        if matches:
            matched.add(matches.popleft())
        else:
            missing.append((index, field))
    return missing, [(index, field) for index, field in enumerate(actual) if index not in matched]


def changed_field_attributes(expected, actual):
    return [name for name in field_attributes if (name in expected) != (name in actual) or expected.get(name) != actual.get(name)]


def compare_form_contracts(expected, actual):
    original, candidate = form_contract(expected), form_contract(actual)
    missing, extra = unmatched_fields(original["fields"], candidate["fields"])
    count = max(len(missing), len(extra))
    changes = []
    while len(changes) < 8 and (missing or extra):
        if not missing:
            index, _ = extra.pop(0)
            changes.append({"source_field": None, "candidate_field": index, "attributes": ["unexpected"]})
            continue
        source_index, field = missing.pop(0)
        if not extra:
            changes.append({"source_field": source_index, "candidate_field": None, "attributes": ["missing"]})
            continue
        selected = min(
            extra,
            key=lambda entry: (
                field.get("name") != entry[1].get("name"),
                field.get("type") != entry[1].get("type"),
                len(changed_field_attributes(field, entry[1])),
                entry[0],
            ),
        )
        extra.remove(selected)
        changes.append({"source_field": source_index, "candidate_field": selected[0], "attributes": changed_field_attributes(field, selected[1])})
    return {
        "form_attributes": [name for name in ["action", "method", "enctype", "requires_session"] if original[name] != candidate[name]],
        "source_field_count": len(original["fields"]),
        "candidate_field_count": len(candidate["fields"]),
        "field_changes": changes,
        "omitted_field_changes": count - len(changes),
    }


def form_repair_feedback(expected, candidates, preferred_index):
    if not candidates:
        return {"candidate_form_index": None, "form_attributes": ["missing"], "source_field_count": len(expected["fields"])}
    comparisons = [(index, compare_form_contracts(expected, candidate)) for index, candidate in enumerate(candidates)]
    index, result = min(
        comparisons,
        key=lambda entry: (
            len(entry[1]["form_attributes"]) + len(entry[1]["field_changes"]) + entry[1]["omitted_field_changes"],
            abs(entry[0] - preferred_index),
            entry[0],
        ),
    )
    return {"candidate_form_index": index, **result}
