def rebuild_proposal(context, images=()):
    def action():
        return {
            "action": "REVISE",
            "reason": "Die ursprünglichen Informationen bleiben vollständig erhalten.",
            "implementation": "Originalinhalt unverändert in einer responsiven nativen Struktur darstellen.",
            "acceptance": ["Originaltext und ursprüngliche Linkziele stimmen auf Desktop und Mobil überein."],
        }

    return {
        "page_index": context["page_index"],
        "overview": "Vollständigen Inhalt des erfassten Originalbereichs erhalten.",
        "layout": "Auf Mobilgeräten eine Spalte und auf Desktop eine übersichtliche gegliederte Darstellung verwenden.",
        "improvements": ["Navigation und Textstruktur passen sich ohne horizontales Überlaufen an die Bildschirmbreite an."],
        "groups": [{"kind": group["kind"], **action()} for group in context["groups"]],
        "overrides": [],
        "capabilities": [
            {
                "id": capability["id"],
                "method": "UNRESOLVED",
                "reason": "Die zusätzliche Funktion benötigt ihren ursprünglichen Ausführungsnachweis.",
                "implementation": "Die Funktion anhand ihres erfassten Originalzustands konkret nachweisen.",
                "acceptance": ["Ausgangszustand, Bedienung und Ergebnis mit dem Original vergleichen."],
            }
            for capability in context["capabilities"]
        ],
        "findings": [
            {"id": item["id"], "resolution": "UNRESOLVED", "reason": "Originalbefund noch nicht geklärt.", "evidence": [item["id"]]}
            for group in context["groups"]
            if group["kind"] == "FINDING"
            for item in group["items"]
        ],
        "blockers": [],
    }


def rebuild_review():
    return {
        "coverage_complete": True,
        "information_preserved": True,
        "functions_feasible": True,
        "media_sharpness_evidenced": True,
        "improvement_explained": True,
        "uncertain": False,
        "findings": [],
    }
