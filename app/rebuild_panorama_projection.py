import hashlib
from pathlib import Path

from app.panorama_projection import panorama_projection_policy


def planning_panorama_projection(source):
    if not any(page.get("panoramas") for page in source.get("pages", [])):
        return {}
    implementation = []
    for name in ["panorama_projection.py", "source_panorama_media.py", "source_panorama_bindings.py"]:
        content = Path(__file__).with_name(name).read_bytes()
        implementation.append({"path": "runner/app/" + name, "sha256": hashlib.sha256(content).hexdigest(), "content": content.decode()})
    return {
        "panorama_projection_adapter": {
            "policy": panorama_projection_policy,
            "implementation_phase": 3,
            "verification_phase": 5,
            "implementation": implementation,
            "contract": (
                "Vorhandener Python-Adapter im Runner, kein aus der Website importierbares Modul. "
                "prepare_panorama_media liest die gesicherten Originalflächen und deren scale/size-Vorgaben. "
                "project_original_face übernimmt scale=1 unverändert. Für scale>1 erzeugt es einen zentrierten Ausschnitt "
                "mit extent=size/scale, offset=(size-extent)/2 und round(extent) Ausgabepixeln. "
                "Es vergrößert nicht, verwendet Lanczos und verlustfreies WebP. "
                "Die zulässigen Größen, Maßstäbe und Bildformen stehen im vollständigen Implementierungsquelltext. "
                "Der Runner bindet die abgeleiteten lokalen Flächen über source_panorama_bindings an die gemeinsame Panorama-Komponente. "
                "Die Ableitungen entstehen erst in Phase 3; ihr Fehlen während der Planung ist kein fehlender Projektionsadapter. "
                "Plane seine konkrete Verwendung anhand der Originalparameter sowie den Vergleich aller Ansichten, Übergänge, "
                "Kanten, Pole und Zoomgrenzen in Phase 5. Das ist eine Implementierungsgrundlage und kein bestandener Bild- oder Funktionsnachweis."
            ),
        }
    }
