import json

from app.build_artifact_layout import build_artifact_directory
from app.build_artifact_records import artifact_records
from app.function_reuse_history import snapshot_field
from app.job_website_planning_pages import public_mapping_element, public_planning_page
from app.website_mapping_checkpoints import mapping_checkpoint_data

design_labels = {
    "usp": "Konkreter Mehrwert gegenüber dem Original",
    "information_distribution": "Informationsverteilung",
    "compact_footer": "Kompakter Footer",
    "overall_effect": "Gesamtwirkung festgelegt",
    "visual_hierarchy": "Visuelle Hierarchie festgelegt",
    "navigation": "Seitenaufbau, Anzahl der Unterseiten und Navigation festgelegt",
    "typography": "Typografie",
    "colors": "Farben",
    "spacing": "Abstände",
    "content_widths": "Inhaltsbreiten",
    "imagery": "Bildsprache",
    "recurring_elements": "Wiederkehrende Elemente",
    "desktop": "Desktop",
    "mobile": "Mobil",
}
owner_labels = {"DESIGN": "Design", "MAPPING": "Mapping", "PAGE_PLANS": "Seitenpläne", "IMPLEMENTATION": "Umsetzung"}
disposition_labels = {"SUPPORT_ONLY": "Technische Unterstützung", "UNNECESSARY": "Entbehrlich", "UNRESOLVED": "Noch ungeklärt"}


def planning_stage_snapshot(build, review, number, name, phase):
    stages = review.get("website_planning", {})
    if stages.get(name, {}).get("round") == number:
        return stages[name]
    if review.get("independent_website"):
        logical = {"DESIGN": "5", "MAPPING": "6", "PAGE_PLANS": "1"}[name]
        result = review.get("phase_results", {}).get(str(number), {}).get(logical, {})
        return result.get("data", {}).get("state", {}).get("website_planning", {}).get(name, {})
    try:
        root = build_artifact_directory(build.id, create=False)
        stages = snapshot_field(root, f"schleife_{number}/phase_{phase}/ergebnis.json", "website_planning")
        return stages.get(name, {}) if stages.get(name, {}).get("round") == number else {}
    except (FileNotFoundError, KeyError, ValueError, OSError):
        return {}


def job_website_planning(build, review, number, phase_index=None):
    record = next((entry for entry in review.get("pipeline", {}).get("rounds", []) if entry["number"] == number), {})
    if not {"5", "6"}.intersection(record.get("phases", {})):
        return {}
    stages = {name: planning_stage_snapshot(build, review, number, name, phase) for name, phase in (("DESIGN", 6), ("MAPPING", 7), ("PAGE_PLANS", 2))}
    if phase_index in {None, 6} and stages["MAPPING"].get("batch_results"):
        stage = stages["MAPPING"]
        stages["MAPPING"] = {**stage, "data": mapping_checkpoint_data(build.id, stage, review["pipeline"].get("policy", 1))}
    design, mapping, plans = [stages[name].get("data", {}) for name in stages]
    fields = ("current_page", "completed_batches", "status", "assignment_policy")
    mapping = {**mapping, **{key: stages["MAPPING"].get(key) for key in fields}}
    plans = {**plans, **{key: stages["PAGE_PLANS"].get(key) for key in ("current_page", "status")}}
    digest = stages["MAPPING"].get("catalogue_sha256")
    catalogue = (
        next(iter(artifact_records("catalogues", build.id, catalogue_sha256=digest, snapshot=True)), None)
        if digest and phase_index in {None, 6}
        else None
    )
    originals = {item["id"]: item for item in catalogue.catalogue["items"]} if catalogue else {}
    result = {}
    for kind, stage in stages.items():
        if phase_index is not None and kind != {5: "DESIGN", 6: "MAPPING", 1: "PAGE_PLANS"}.get(phase_index):
            continue
        if not stage:
            continue
        pages = list(design.get("pages", []))
        if kind == "PAGE_PLANS":
            pages.append({"id": "__global__", "title": "Gesamtplan"})
        public = [public_planning_page(page, mapping, plans, originals, kind) for page in pages]
        findings = list(stage.get("data", {}).get("findings", []))
        known = {finding["id"] for finding in findings}
        findings.extend(
            finding
            for finding in review.get("website_planning_findings", [])
            if finding["round"] == number and finding["reported_by"] == kind and finding["id"] not in known
        )
        result[kind] = {
            "status": stage["status"],
            "attempted_response": json.dumps(list(stage["batch_failures"].values()), ensure_ascii=False, indent=2)
            if kind == "MAPPING" and stage.get("batch_failures")
            else json.dumps(stage["draft_response"], ensure_ascii=False, indent=2)
            if "draft_response" in stage
            else None,
            "validation_errors": stage.get("validation_errors", [stage["error"]] if stage.get("error") else []),
            "decisions": [{"label": label, "value": design[key]} for key, label in design_labels.items() if key in design]
            if kind == "DESIGN"
            else [{"label": "Zuordnung abgeschlossen", "value": "Ja" if stages["MAPPING"].get("status") == "COMPLETED" else "Nein"}]
            if kind == "PAGE_PLANS"
            else [
                {
                    "label": "Originalfunktion ohne Seitenzuordnung",
                    "value": entry["id"] + " · " + disposition_labels[entry["decision"]] + " · " + entry["reason"],
                }
                for entry in mapping.get("function_dispositions", {}).values()
            ],
            "pages": public,
            "discarded": [public_mapping_element(element, originals) for element in mapping.get("discarded", [])] if kind == "MAPPING" else [],
            "findings": [
                ("Dokumentierter Hinweis · " if finding.get("status") == "DOCUMENTED" else "Offener Befund · ")
                + finding["subject"]
                + ": "
                + finding["reason"]
                + " · Zuständig: "
                + owner_labels[finding["owner"]]
                + " · "
                + finding["next_action"]
                for finding in findings
            ]
            + ([stage["error"]] if stage.get("error") else []),
            "planned_functions": sum(function["planned"] for page in public for function in page["functions"]),
            "total_functions": sum(len(page["functions"]) for page in public),
        }
        if kind == "DESIGN":
            result[kind]["decisions"].extend(
                {"label": "Originalschwäche → Verbesserung → Besuchernutzen", "value": json.dumps(entry, ensure_ascii=False)}
                for entry in design.get("improvements", [])
            )
            result[kind]["decisions"].extend(
                {"label": "Bildposition und Aussage", "value": json.dumps(entry, ensure_ascii=False)} for entry in design.get("image_positions", [])
            )
            if stage.get("work_step"):
                result[kind]["decisions"].insert(0, {"label": "Aktueller Arbeitsschritt", "value": stage["work_step"]})
            if stage.get("value_assessment"):
                result[kind]["decisions"].append(
                    {"label": "Originalbewertung und Mehrwert", "value": json.dumps(stage["value_assessment"], ensure_ascii=False)}
                )
        if kind == "MAPPING" and stage.get("assignment_policy") == 2:
            total = stage.get("element_total", 0)
            size = stage.get("batch_size", 64)
            completed = len([key for key in stage.get("completed_batches", []) if key.startswith("elements:")])
            result[kind]["decisions"].insert(
                0,
                {
                    "label": "Originalpositionen zugeordnet",
                    "value": f"{len(mapping.get('elements', {}))}/{total} · Pakete {completed}/{(total + size - 1) // size}",
                },
            )
    return result
