import math

from app.media_process import MediaUnavailable
from app.panorama_quality_readings import panorama_readings, source_panorama_assessment
from app.panorama_reference_cache import original_panorama_record
from app.panorama_variant_candidates import panorama_scene_groups
from app.source_function_inventory import inventory_digest


def panorama_variant_identity(customer_id, source, proposal, library):
    if not isinstance(source, dict) or not isinstance(source.get("pages"), list):
        raise MediaUnavailable("Authentischer Originalwürfel benötigt den vollständigen eigenen Originalbestand")
    groups = panorama_scene_groups(source)
    value = {"version": 1, "source_sha256": inventory_digest(source)}
    contents = {}
    for name in ["source", "candidate"]:
        group = proposal[name]
        if group not in groups or not math.isfinite(group["scale"]) or not 1 <= group["scale"] <= 2:
            raise MediaUnavailable("Originalwürfel-Variante benötigt ihre vollständige eigene Originalgeometrie")
        faces, qualities = [], []
        for url in group["faces"]:
            entry = library.get(url)
            record = original_panorama_record(customer_id, entry.get("source_sha256"), group["size"]) if entry else None
            if record is None:
                raise MediaUnavailable("Originalwürfel-Vergleich benötigt jede eigene unveränderte authentische Referenz")
            original = {"source_sha256": record.sha256, "size": [group["size"]] * 2}
            readings = panorama_readings(customer_id, original)
            if len(readings) != 2:
                raise MediaUnavailable("Originalwürfel-Vergleich benötigt zwei vollständige ursprüngliche Qualitätslesungen")
            if name == "candidate" and source_panorama_assessment(readings)["decision"] != "KEEP":
                raise MediaUnavailable("Größerer authentischer Würfel besitzt noch nicht sechs scharf bestätigte Originalflächen")
            faces.append({"url": url, "sha256": record.sha256})
            qualities.append(inventory_digest(readings))
            contents[url] = record.content
        value[name] = {**group, "faces": faces, "quality_readings": qualities}
    if value["candidate"]["size"] < value["source"]["size"] * 1.25:
        raise MediaUnavailable("Authentischer Ersatzwürfel benötigt tatsächlich größere Originalbilder")
    return value, contents
