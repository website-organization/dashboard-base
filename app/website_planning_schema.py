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
    return strict_object(
        {
            "overall_effect": text,
            "visual_hierarchy": text,
            "navigation": text,
            "typography": text,
            "colors": text,
            "spacing": text,
            "content_widths": text,
            "imagery": text,
            "recurring_elements": text,
            "desktop": text,
            "mobile": text,
            "pages": collection(
                strict_object(
                    {
                        "id": {**identifier, "description": "Eindeutige Seitenkennung, mit der diese Seite unter links referenziert wird."},
                        "path": {**identifier, "description": "Relativer HTML-Dateipfad; nicht als Zielseitenkennung unter links verwenden."},
                        "title": text,
                        "purpose": text,
                        "links": {
                            **collection(identifier),
                            "description": "Interne Kennungen aus pages[].id, jede einmal. Keine HTML-Dateipfade, URLs, tel: oder mailto:.",
                        },
                    }
                ),
                1,
            ),
            "findings": collection(finding_schema(classified=True)),
            "corrections": correction_schema(),
        }
    )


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
