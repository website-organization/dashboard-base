from app.assessment_context import phase_assessments
from app.pipeline_failure_types import round_failures
from app.website_mapping_findings import mapping_finding_instructions, normalize_mapping_findings
from app.website_mapping_media import image_source_urls, validate_media_assignment
from app.website_mapping_placements import normalize_mapping_placements
from app.website_mapping_policy import mapping_batch_size, mapping_model_options
from app.website_mapping_response import mapping_batch_schema, mapping_response_diagnostic
from app.website_planning_state import planning_response
from app.website_planning_validation import validate_mapping


def map_original_batch(progress, context, items):
    if not 1 <= len(items) <= mapping_batch_size:
        raise ValueError(f"Ein Mappingaufruf benötigt zwischen 1 und {mapping_batch_size} Katalogeinträgen")
    page_ids = [entry["id"] for entry in context["design"]["pages"]]
    aliases = context.get("image_aliases", {})
    items = [{**item, "image_source_urls": image_source_urls(item, context["source"], aliases)} for item in items]
    captured = {}

    def remember(raw):
        captured["raw_response"] = raw

    try:
        with phase_assessments(None):
            result = planning_response(
                progress,
                context["phase_rules"]
                + mapping_finding_instructions
                + (
                    " Bewerte jede beauftragte Originalposition genau einmal für sämtliche vorgesehenen Zielseiten gemeinsam. "
                    "Ordne sie unmittelbar allen tatsächlich passenden Zielseiten in placements zu oder verwerfe sie begründet. "
                    "Gemeinsam genutzte Inhalte benötigen mehrere placements derselben Entscheidung, keine erneute Bewertung je Seite. "
                    "Die vollständige Liste unter design.pages ist verbindlich; erfinde keine Zielseiten. "
                    "elements ist ein Objekt: Jede beauftragte Katalogkennung ist ein verpflichtendes Feld mit genau einer Entscheidung. "
                    "Füge innerhalb der Entscheidung kein weiteres id-Feld hinzu. Lasse keine Kennung aus, auch bei Unklarheiten. "
                    "Begründe Weglassen ausdrücklich mit DISCARD; dokumentiere Unklarheiten unter reason und findings. "
                    "DISCARD verlangt UNNECESSARY und leere placements; alle anderen Behandlungen verlangen mindestens einen Einsatzort. "
                    "original_finding_resolution muss nur für FINDING gesetzt sein und bei allen anderen Katalogtypen null bleiben. "
                    "Verwende ausschließlich den vollständigen Designplan und die beigefügten Originalpositionen samt ihrer Herkunftsbelege. "
                    "design_image_positions ordnet über identische Dateiinhalte belegte Designvorgaben diesem Bild zu. "
                    "byte_identical_positions bündelt bytegleiche Bildpositionen mit sämtlichen Quellen und Einsatzorten. "
                    "Entscheide für dieses Bild einmal gemeinsam unter der äußeren Kennung und berücksichtige alle gebündelten Positionen. "
                    "Die inneren Kennungen dienen ausschließlich als Herkunftsnachweis und benötigen keine eigenen Entscheidungen. "
                    "Übernimm deren Motiv, Behandlung und Einsatzort verbindlich; dieselben Motive nur wie im Design vorgesehen wiederholen. "
                    "Frühere Ergebnisse werden nicht zusätzlich herangezogen; corrections bleibt in diesem Zuordnungsaufruf leer."
                ),
                mapping_batch_schema(items, page_ids, context["design"].get("findings", [])),
                {"design": context["design"], "original_elements": items},
                response_observer=remember,
                document_input=False,
                **mapping_model_options,
            )
        result = {**result, "elements": [{"id": key, **entry} for key, entry in result["elements"].items()]}
        normalize_mapping_placements(progress, context, result, items)
        validate_mapping(result, items)
        originals = {item["id"]: item for item in items}
        for element in result["elements"]:
            validate_media_assignment(element, originals[element["id"]], context["source"], aliases)
        return normalize_mapping_findings(result, items, context["design"])
    except round_failures as error:
        diagnostic = mapping_response_diagnostic(captured.get("raw_response"), [item["id"] for item in items], error)
        error.mapping_diagnostic = diagnostic
        error.validation_errors = diagnostic["errors"]
        raise
