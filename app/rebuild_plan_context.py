import re
from collections import defaultdict

from app.rebuild_missing_images import missing_image_decisions
from app.rebuild_panorama_facts import original_panorama_facts
from app.rebuild_plan_dependencies import embedded_original_evidence, related_original_pages
from app.rebuild_plan_materials import scope_rebuild_materials
from app.rebuild_scope_policy import rebuild_scope_instructions
from app.rebuild_source_projection import apply_original_projection, native_original_projection
from app.rebuild_static_aliases import planned_alias_entries
from app.rebuild_text_delivery import rebuild_text_delivery
from app.source_empty_links import removable_empty_links
from app.source_function_evidence import source_function_evidence
from app.source_function_inventory import inventory_digest, source_function_inventory
from app.source_link_corrections import original_link_corrections
from app.source_missing_images import missing_image_urls
from app.source_model_archive import include_model_viewer_evidence
from app.source_panorama_localization import panorama_loading_localizations
from app.source_routes import page_routes
from app.source_text_delivery_positions import bind_delivery_text_positions

capability_fields = {"form": "forms", "control": "interactive_elements", "script": "scripts", "panorama": "panoramas"}


def original_scope_groups(items):
    groups = defaultdict(list)
    for item in items:
        groups[item["kind"]].append(item)
    return [{"kind": kind, "items": sorted(values, key=lambda item: item["id"]), "positions": len(values)} for kind, values in sorted(groups.items())]


def original_capability_references(capability, items, original):
    match = re.fullmatch(r"p[0-9]+:(form|control|script|panorama)([0-9]+)", capability["id"])
    if not match:
        raise ValueError("Nachbauplan benötigt eine eindeutig inventarisierte Originalfunktion")
    kind, index = match[1], int(match[2])
    fields = {capability_fields[kind]: {index}}
    if kind == "control":
        fields["catalog_states"] = {position for position, entry in enumerate(original.get("catalog_states", [])) if entry["control"] == index}
        fields["embedded_maps"] = {position for position, entry in enumerate(original.get("embedded_maps", [])) if entry["control"] == index}
        fields["embedded_map_assets"] = {
            position for position, entry in enumerate(original.get("embedded_map_assets", [])) if entry["control"] == index
        }
    references = [
        item["id"]
        for item in items
        if any(origin["collection"] == "source" and origin.get("position") in fields.get(origin.get("field"), set()) for origin in item["origins"])
    ]
    if not references:
        reference = original.get("rendered_control_positions", {}).get(str(index)) if kind == "control" else None
        if reference and any(item["id"] == reference for item in items):
            references = [reference]
        else:
            raise ValueError("Nachbauplan kann eine Originalfunktion keiner gesicherten Originalposition zuordnen")
    return {"id": capability["id"], "kind": capability["kind"], "original_positions": references, "source": capability["source"]}


class RebuildContexts:
    def __init__(self, review, catalogue, materials=None):
        self.review = review
        self.failed_images = {url: review["source_image_unavailable"][url] for url in missing_image_urls(review)}
        self.projection = native_original_projection(review["source"], catalogue)
        self.source = apply_original_projection(review["source"], self.projection)
        self.inventory = source_function_inventory(self.source)
        self.routes = page_routes(self.source)
        self.static_aliases = planned_alias_entries(review, self.source, self.routes)
        self.indices = {page["url"]: index for index, page in enumerate(self.source["pages"])}
        self.identity = {
            "source_sha256": inventory_digest(review["source"]),
            "original_audit_sha256": inventory_digest(review["original_audit"]),
            "original_catalogue_sha256": inventory_digest(catalogue),
            "generation_source_sha256": inventory_digest(self.source),
        }
        if (
            catalogue.get("source_sha256") != self.identity["source_sha256"]
            or catalogue.get("audit_sha256") != self.identity["original_audit_sha256"]
        ):
            raise ValueError("Nachbauplan benötigt den unveränderten Originalpositionsbestand des aktuellen Browserabgleichs")
        self.limitations, self.materials = catalogue["limitations"], materials
        self.positions, self.verified_plans, self.form_variants = defaultdict(list), {}, {}
        for item in catalogue["items"]:
            origins = defaultdict(list)
            for origin in item["origins"]:
                origins[origin["page"]].append(origin)
            for page_index, values in origins.items():
                self.positions[page_index].append({**item, "origins": values})

    def page(self, page_index, include_dependencies=True):
        if page_index is not None and (type(page_index) is not int or not 0 <= page_index < len(self.source["pages"])):
            raise ValueError("Nachbauplan benötigt eine vorhandene Originalseite oder den globalen Originalbestand")
        items = self.positions[page_index]
        if not items:
            raise ValueError("Nachbauplan darf keinen leeren oder nicht erfassten Originalbereich bewerten")
        original = self.source["pages"][page_index] if page_index is not None else None
        functions = self.inventory["pages"][page_index]["capabilities"] if original else []
        missing = {}
        for key, values in self.inventory.items():
            if key.startswith("missing_") and values:
                selected = [value for value in values if page_index is None or value.get("source_page", value.get("page")) == page_index]
                if selected:
                    missing[key] = selected
        if issues := [entry for entry in self.projection["issues"] if page_index is None or entry["page"] == page_index]:
            missing["rendered_form_contracts"] = issues
        prepared = scope_rebuild_materials(self.materials, original, page_index) if self.materials else {"available_methods": ["STATIC_NATIVE"]}
        related = related_original_pages(self, original)
        dependencies = [entry["page_index"] for entry in related if original is None or entry["embedded"]]
        embedded = embedded_original_evidence(self, related) if include_dependencies else []
        if embedded:
            prepared["available_methods"] = [*prepared["available_methods"], "LOCAL_FRAME_WITH_OWN_VERIFIED_PAGE"]
        context = {
            **self.identity,
            "page_index": page_index,
            "coverage_sha256": inventory_digest([{key: item[key] for key in ["id", "origins"]} for item in items]),
            "path": self.routes[original["url"]] if original else None,
            "groups": original_scope_groups(items),
            "capabilities": [original_capability_references(value, items, original) for value in functions],
            "manufacturer_evidence": source_function_evidence(self.inventory["pages"][page_index]) if original else [],
            "source_limitations": self.limitations,
            "source_capture_complete": self.inventory["capture_complete"],
            "available_methods": prepared["available_methods"],
            "prepared_materials": prepared,
            "visual_evidence": prepared.get("original_views", []),
            "prepared_visual_evidence": prepared.get("prepared_visuals", []),
            "related_original_pages": related,
            "verified_dependency_plans": [self.verified_plans[index] for index in dependencies if index in self.verified_plans],
            "embedded_original_evidence": embedded,
            "missing_source_information": missing,
            "required_positions": len(items),
            "required_occurrences": sum(len(item["origins"]) for item in items),
        }
        include_model_viewer_evidence(context, self.review, original)
        if original and (failed := missing_image_decisions(original, items, self.failed_images)):
            context["removable_failed_images"] = failed
        if page_index in self.static_aliases:
            context["static_alias_entries"] = self.static_aliases[page_index]
        if original and (empty := removable_empty_links(self.review["source"]["pages"][page_index], page_index, items)):
            context["removable_empty_links"] = empty
        if corrections := original_link_corrections(self.source, page_index):
            context["original_link_corrections"] = corrections
        if facts := original_panorama_facts(self.source, self.routes, page_index, related):
            context["panorama_facts"] = facts
        if localizations := panorama_loading_localizations(self.source, page_index):
            context["panorama_loading_localizations"] = localizations
        if delivery := rebuild_text_delivery(self.review, self.source, page_index):
            context["text_delivery"] = bind_delivery_text_positions(delivery, self.review["source"], self.source, self.positions, self.projection)
        if original is None and len(items) > 256:
            context["archive_table_policy"] = 1
        if instructions := rebuild_scope_instructions(context):
            context["scope_policy_sha256"] = inventory_digest(instructions)
        return context
