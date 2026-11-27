from app.rebuild_dependency_bindings import dependency_binding_instructions
from app.rebuild_hidden_media import hidden_media_instructions


def planning_phase_instructions(context):
    if context.get("prepared_materials", {}).get("phase") != "ORIGINAL_PLANNING":
        return dependency_binding_instructions(context) + hidden_media_instructions(context)
    instructions = (
        " Verbindliche Phasengrenze ORIGINAL_PLANNING: Alle folgenden Aussagen über vorbereitete Ausgabe-Dateien gelten nur, "
        "wenn solche Dateien tatsächlich im Auftrag vorliegen. In dieser Phase existiert ausschließlich das gesicherte Original mit "
        "seinen Ansichten, Medien und vorhandenen gemeinsamen Komponenten. Es gibt noch keine Website-Module, Adapter oder Ausgabeansichten. "
        "ORIGINAL_PANORAMA_TEXTURES zeigt nummeriert jede gesicherte Originaltextur samt Original-URL und Prüfsumme. "
        "Die verkleinerten Ansichten dienen der Inhaltsübersicht. Schärfe und Projektion der Ausgabe sind erst nach der Umsetzung zu prüfen. "
        "Erstelle oder verlange in dieser Phase keinen Website-Code, keinen Testbuild und keine Ausführungsprüfung des Nachbaus. "
        "Die Nachbauplanung liest nur Originalbelege und vorhandenen Komponentencode. Eine separate Planfreigabe findet nicht statt. "
        "Benenne konkret die später zu erzeugenden Seiten, Medienzuordnungen und gegebenenfalls eigenen Adapter mit ihren Aufgaben und "
        "Schnittstellen sowie den Abnahmekriterien. Modulvorbereitung, Medienverbesserung, Codegenerierung und Formatierung erfolgen "
        "erst im Umsetzungsschritt. Danach entsteht der vollständige Prüfplan; erst im fünften Schritt folgen sämtliche Prüfungen der Vorschau. "
        "Bewerte functions_feasible anhand des Originals und des vorhandenen Codes sowie der konkreten Umsetzungsspezifikation. "
        "Bewerte media_sharpness_evidenced in diesem Plan anhand des belegten Originalmaterials und eines umsetzbaren Medienpfads mit "
        "konkreten Größen- und Qualitätskriterien. Das ist keine Schärfefreigabe einer noch nicht erzeugten Ausgabe. "
        "Ein ausstehender Build-, Browser- oder Projektionsnachweis der künftigen Vorschau gehört zu acceptance. "
        "Ein unbekannter Originalzustand, fehlender Zugang oder eine nicht konkret umsetzbare Funktion bleibt mit Ursache und nächstem "
        "Arbeitsschritt als blocker dokumentiert. Erfinde keine Daten, Funktionen, Qualitätsbelege oder Freigaben. "
    )
    if context.get("prepared_materials", {}).get("original_image_information"):
        instructions += (
            " original_image_information enthält bereits unabhängig gelesene Originalinformationen mit URL und identischer "
            "Originaldatei-Prüfsumme. Übernimm diesen bestätigten Wortlaut vollständig in die konkrete Umsetzungsspezifikation. "
            "Verlange keine erneute Abschrift aus einer verkleinerten Übersicht und keine bereits erzeugte HTML-Ausgabe. "
            "Die spätere Abnahme muss den umgesetzten Wortlaut und die erhaltenen ursprünglichen Bildinformationen prüfen. "
        )
    if context.get("prepared_materials", {}).get("original_download_information"):
        instructions += (
            " original_download_information enthält gesicherte Downloadbytes mit Typ, Prüfsumme und Herkunft. Ein recovery-Nachweis "
            "dokumentiert eine geprüfte offizielle Ersatzfassung für einen defekten Originalverweis. Plane diese funktionsfähige "
            "gleichwertige oder bessere Ersetzung ausdrücklich mit Grund und Herkunft; behaupte nicht, die fehlende historische "
            "Originaldatei wiederhergestellt zu haben. Dateierstellung und Download-Browserprüfung folgen erst nach der Planung. "
        )
    return instructions + dependency_binding_instructions(context) + hidden_media_instructions(context)
