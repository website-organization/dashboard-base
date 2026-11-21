from copy import deepcopy

from app.source_function_inventory import inventory_digest
from app.source_panorama_loading import panorama_loading_requirement

loading_labels = {
    "de": "Rundgang wird geladen",
    "en": "Loading...",
    "fr": "Chargement de la visite",
    "es": "Cargando la visita",
    "ru": "Загрузка тура",
}


def panorama_loading_localizations(source, page_index):
    languages = {index: page.get("language", "").lower().split("-")[0] for index, page in enumerate(source["pages"])}
    known = {index: language for index, language in languages.items() if language in loading_labels}
    shared_language = len({language for language in languages.values() if language}) == 1 and len(set(known.values())) == 1
    indices = range(len(source["pages"])) if page_index is None else [page_index]
    result = []
    for index in indices:
        language = languages[index]
        language_sources = [index] if language in loading_labels else list(known) if not language and shared_language else []
        if not language_sources or (original := panorama_loading_requirement(source["pages"][index])) is None:
            continue
        language = known[language_sources[0]]
        label = loading_labels[language]
        if original["label"] != label:
            result.append(
                {
                    "policy": 1,
                    "id": f"p{index}:panorama0",
                    "source_page": index,
                    "language": language,
                    "language_sources": language_sources,
                    "original": original,
                    "label": label,
                }
            )
    return result


def validate_loading_localization_plan(plan, context):
    capabilities = {entry["id"]: entry for entry in plan["capabilities"]}
    for entry in context.get("panorama_loading_localizations", []):
        if entry["source_page"] != context["page_index"]:
            continue
        capability = capabilities.get(entry["id"], {})
        if capability.get("method") != "SHARED_PANORAMA" or entry["label"] not in capability.get("implementation", ""):
            raise ValueError("Rundgangsplan muss seine belegte lokalisierte Ladeanzeige ausdrücklich als Überarbeitung vorsehen")


def approved_panorama_loading(original, localization, approved):
    if not approved or "panorama_loading_localizations" not in approved:
        return original
    if localization not in approved["panorama_loading_localizations"] or localization["original"] != original:
        raise ValueError("Lokalisierte Rundgangsanzeige benötigt ihren eigenen unabhängig geprüften Originalvertrag")
    return {
        **deepcopy(original),
        "policy": 2,
        "label": localization["label"],
        "original_label": original["label"],
        "language": localization["language"],
        "localization_sha256": inventory_digest(localization),
    }
