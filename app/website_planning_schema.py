from app.function_plan_schema import strict_object

text = {"type": "string", "minLength": 1}
identifier = {"type": "string", "minLength": 1, "maxLength": 160}


def collection(items, minimum=0):
    return {"type": "array", "minItems": minimum, "items": items}


def finding_schema(classified=False):
    fields = {
        "owner": {"type": "string", "enum": ["DESIGN", "MAPPING", "IMPLEMENTATION"]},
        "page_id": {"type": ["string", "null"]},
        "subject": text,
        "reason": text,
        "next_action": text,
    }
    if classified:
        fields["status"] = {"type": "string", "enum": ["OPEN", "DOCUMENTED"]}
    return strict_object(fields)


def correction_schema():
    return collection(strict_object({"finding_id": identifier, "reference": text, "reason": text}))


def design_schema():
    from app.website_design_schema import design_schema as schema

    return schema()


def mapping_schema(item_ids, page_ids):
    placement = strict_object(
        {
            "page_id": {"type": "string", "enum": page_ids},
            "location": text,
            "display_size": text,
            "crop": {"type": ["string", "null"]},
            "improvement": {"type": ["string", "null"]},
        }
    )
    return strict_object(
        {
            "elements": collection(
                strict_object(
                    {
                        "id": {"type": "string", "enum": item_ids},
                        "necessity": {"type": "string", "enum": ["REQUIRED", "USEFUL", "UNNECESSARY"]},
                        "treatment": {"type": "string", "enum": ["PRESERVE", "IMPROVE", "REPLACE", "DISCARD"]},
                        "reason": text,
                        "replacement": {"type": ["string", "null"]},
                        "execution_target": {
                            "type": ["string", "null"],
                            "enum": ["IMPLEMENTATION", "MEDIA_PREPARATION", None],
                            "description": "MEDIA_PREPARATION erzeugt eine Bilddatei; HTML, CSS, Entfernen oder Layout sind IMPLEMENTATION.",
                        },
                        "media_work": {
                            "anyOf": [
                                {"type": "null"},
                                strict_object(
                                    {
                                        "action": {"type": "string", "enum": ["ENHANCE", "REPLACE"]},
                                        "source_url": text,
                                        "instruction": text,
                                        "expected_result": text,
                                    }
                                ),
                            ]
                        },
                        "original_finding_resolution": {
                            "type": ["string", "null"],
                            "enum": ["PRESERVE_ADDITION", "REIMPLEMENT_FUNCTION", "ORIGINAL_DEFECT", "SUPPORT_ONLY", "UNRESOLVED", None],
                        },
                        "placements": collection(placement),
                    }
                )
            ),
            "findings": collection(finding_schema()),
            "corrections": correction_schema(),
        }
    )


def page_plan_schema(item_ids, function_ids, methods=("STATIC_NATIVE",)):
    reference = {"type": "string", "enum": item_ids} if item_ids else identifier
    function = strict_object(
        {
            "id": {"type": "string", "enum": function_ids} if function_ids else identifier,
            "section_id": identifier,
            "method": {"type": "string", "enum": list(methods)},
            "implementation": text,
            "interaction": text,
            "states": collection(strict_object({"name": text, "behavior": text}), 1),
        }
    )
    return strict_object(
        {
            "overview": text,
            "shared_components": text,
            "desktop": text,
            "mobile": text,
            "sections": collection(
                strict_object(
                    {"id": identifier, "title": text, "layout": text, "desktop": text, "mobile": text, "element_ids": collection(reference)}
                ),
                1,
            ),
            "functions": collection(function),
            "element_plans": collection(
                strict_object({"id": reference, "section_id": identifier, "implementation": text, "desktop": text, "mobile": text})
            ),
            "findings": collection(finding_schema()),
            "corrections": correction_schema(),
        }
    )
