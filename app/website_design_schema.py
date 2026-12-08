from app.function_plan_schema import strict_object
from app.website_planning_schema import collection, correction_schema, finding_schema, identifier, text


def design_schema():
    return strict_object(
        {
            "usp": text,
            "improvements": collection(
                strict_object({"original_weakness": text, "improvement": text, "visitor_benefit": text, "page_ids": collection(identifier, 1)}), 1
            ),
            "image_positions": collection(
                strict_object(
                    {
                        "source_reference": text,
                        "page_ids": collection(identifier, 1),
                        "placement": text,
                        "message": text,
                        "visitor_benefit": text,
                        "original_suitability": text,
                        "treatment": {"type": "string", "enum": ["PRESERVE", "IMPROVE", "REPLACE", "DISCARD"]},
                        "instruction": text,
                    }
                )
            ),
            "favicon": {**text, "description": "Konkretes Motiv und Erzeugungsprompt für das passende Favicon der Website."},
            "information_distribution": text,
            "compact_footer": text,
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
