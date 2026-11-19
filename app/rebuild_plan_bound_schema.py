from app.rebuild_plan_schema import rebuild_plan_schema

bound_schema_policy = 1


def bound_rebuild_plan_schema(context):
    schema = rebuild_plan_schema()
    properties = schema["properties"]
    properties["page_index"]["enum"] = [context["page_index"]]
    groups = [group["kind"] for group in context["groups"]]
    capabilities = [entry["id"] for entry in context["capabilities"]]
    findings = [entry["id"] for group in context["groups"] if group["kind"] == "FINDING" for entry in group["items"]]
    budget = 800
    for name, field, identifiers in [("groups", "kind", groups), ("capabilities", "id", capabilities), ("findings", "id", findings)]:
        values = sorted(set(identifiers))
        if len(values) > properties[name]["maxItems"]:
            raise ValueError("Originalbereich überschreitet die begrenzte Nachbauplan-Zuordnung")
        properties[name]["minItems"] = properties[name]["maxItems"] = len(values)
        if values and len(values) <= budget and sum(map(len, values)) <= 12000:
            fields = properties[name]["items"]["properties"]
            fields[field] = {**fields[field], "enum": values}
            budget -= len(values)
    return schema
