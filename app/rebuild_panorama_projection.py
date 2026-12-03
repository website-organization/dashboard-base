import hashlib
from pathlib import Path

from app.panorama_projection import panorama_projection_policy
from app.website_pipeline_phases import phase_position


def planning_panorama_projection(source, pipeline=None):
    if not any(page.get("panoramas") for page in source.get("pages", [])):
        return {}
    independent = (pipeline or {}).get("policy", 1) >= 3
    implementation = []
    names = ["panorama_projection.py", "source_panorama_media.py"]
    if not independent:
        names.append("source_panorama_bindings.py")
    for name in names:
        content = Path(__file__).with_name(name).read_bytes()
        implementation.append({"path": "runner/app/" + name, "sha256": hashlib.sha256(content).hexdigest(), "content": content.decode()})
    return {
        "panorama_projection_adapter": {
            "policy": panorama_projection_policy,
            "implementation_phase": phase_position(pipeline or {}, 2) + 1,
            "verification_phase": phase_position(pipeline or {}, 4) + 1,
            "frontend_binding": "OWN_PROJECT" if independent else "SHARED_PANORAMA",
            "implementation": implementation,
            "contract": (
                "Vorhandener Python-Adapter im Runner, kein aus der Website importierbares Modul. "
                "prepare_panorama_media liest die gesicherten Originalflächen und deren scale/size-Vorgaben. "
                "project_original_face übernimmt scale=1 unverändert. Für scale>1 erzeugt es einen zentrierten Ausschnitt "
                "mit extent=size/scale, offset=(size-extent)/2 und round(extent) Ausgabepixeln. "
                "Es vergrößert nicht, verwendet Lanczos und verlustfreies WebP. "
                "Die zulässigen Größen, Maßstäbe und Bildformen stehen im vollständigen Implementierungsquelltext. "
                + (
                    "Der Runner stellt die abgeleiteten Flächen im eigenen Website-Projekt bereit. "
                    "Die Umsetzung baut den eigenen Player anhand der Originalparameter und lokalen Pfade aus media_library. "
                    "Runner-Code oder Code anderer Websites darf nicht importiert werden. "
                    if independent
                    else "Der Runner bindet lokale Flächen über source_panorama_bindings an die gemeinsame Panorama-Komponente. "
                )
                + "Die Ableitungen entstehen erst während der Umsetzung; ihr Fehlen während der Planung ist kein fehlender Projektionsadapter. "
                "Plane seine konkrete Verwendung anhand der Originalparameter sowie den Vergleich aller Ansichten, Übergänge, "
                "Kanten, Pole und Zoomgrenzen während der Prüfung. Dies ist kein bestandener Bild- oder Funktionsnachweis."
            ),
        }
    }
