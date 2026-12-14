from app.rebuild_dependency_cycles import cycle_planning_instructions
from app.rebuild_planning_phase import planning_phase_instructions
from app.rebuild_scope_binding import bound_scope_instructions as bound_scope_instructions
from app.source_map_instructions import collection_planning_instructions
from app.source_navigation_title import navigation_title_instructions


def rebuild_scope_instructions(context):
    instructions = planning_phase_instructions(context)
    if context.get("page_index") is not None and any(
        item.get("source", {}).get("content_state") in {"NAVIGATION_ONLY", "SPARSE"}
        for group in context.get("groups", [])
        if group["kind"] == "DOCUMENT"
        for item in group["items"]
    ):
        instructions += (
            " Die Originalseite ist inhaltsarm. Erhalte ihren Pfad, vorhandene Informationen und Funktionen. "
            "Begründe in der Dokumententscheidung, was mit der leeren Fläche geschieht. Plane im Hauptinhalt eine konkrete Orientierung "
            "mit einer passenden vorhandenen Besucheraktion. Nenne deren Beschriftung, belegtes Ziel und Bedienprüfung auf Desktop und Mobil. "
            "Wähle ein zur Seitensprache passendes Originalziel, etwa Kontakt oder Sprachstartseite. Falls kein geeignetes Ziel existiert, "
            "begründe eine andere anhand des Originals umsetzbare Orientierung. Erfinde keine Angebote, Termine oder Nachrichten. "
            "Prüfe unabhängig, ob die Orientierung im Hauptinhalt tatsächlich geplant ist. Weniger Weißraum oder bestehende Links "
            "allein in Kopfzeile, Breadcrumb oder Footer genügen dafür nicht. "
        )
    if context.get("panorama_loading_localizations"):
        instructions += (
            " panorama_loading_localizations bindet die Original-Ladeanzeige an ihre gesicherte Skriptdatei und die belegte Seitensprache. "
            "language_sources nennt die gesicherten sprachgebenden Originalseiten; bei fehlender eigener Sprache ist nur eine "
            "eindeutige gemeinsame Seitensprache zulässig. Dokumentiere die Überarbeitung mit dem exakten label in implementation "
            "der eigenen SHARED_PANORAMA-Funktion. Fortschrittsprozent, Ressourcenende, Zurücksetzen und Schließen bleiben verbindlich. "
        )
    if any(entry.get("kind") == "ORIGINAL_RESOURCE_BITMAP_OVERVIEW" for entry in context.get("prepared_visual_evidence", [])):
        instructions += (
            " ORIGINAL_RESOURCE_BITMAP_OVERVIEW zeigt zusätzlich sämtliche eigenen gesicherten technischen Rasterbilder, "
            "die noch nicht durch die vorbereitete Medienbibliothek abgedeckt sind. Alle Bildzustände werden vollständig und unbeschnitten gezeigt. "
            "preview_width und preview_height kennzeichnen verkleinerte Vorschauen; width und height nennen die unveränderten Originalmaße. "
            "Nutze für Details die separat bereitgestellten Originalbilder. Die Vorschau verändert keine Originaldatei. "
            "members bindet jede nummerierte Kachel an Originaladresse, Antwortprüfsumme und Ressourcenkennung. frame ist nullbasiert; "
            "frame_count und duration_ms beschreiben sämtliche vollständig decodierten Animationszustände. Grauer Grund zeigt Transparenz. "
            "Prüfe alle diese Originalbilder gemeinsam mit den eigenen MEDIA-/RESOURCE-Positionen und Stylesheets, nicht nur ihre Dateinamen. "
            "Technische Grafiken dürfen durch konkret geplante native/CSS-Darstellungen gleichwertig ersetzt werden; ordne jede Position zu. "
            "Erhalte alle Besucherinformationen und Funktionen. Schriftdateien sind keine Rasterbilder dieser Übersicht. "
        )
    if context.get("archive_table_policy") == 1:
        instructions += (
            " Archiv-Feldtabellen sind vollständig verlustfrei: fields nennt die ursprünglichen Feldnamen, "
            "rows füllt diese für jeden Datensatz in derselben Reihenfolge. Keine Zeile oder Spalte ist eine Stichprobe. "
            "groups[].source_columns.rows[i] ist der vollständige source-Wert von groups[].items[i]. "
            "ARCHIVE_INTEGRITY.source.assignment_columns rekonstruiert vollständig source.assignments. "
            "Kennungen, Reihenfolge, Zuordnungen, Prüfsummen und alle Herkunftsstellen bleiben unverändert; löse jede Zeile vollständig auf. "
        )
    if any(entry.get("archive_execution") for entry in context.get("visual_evidence", [])):
        instructions += (
            " visual_evidence.archive_execution bindet gespeicherte Original-Skriptfehler an den vollständigen Archivbrowserbeleg. "
            "Beachte dessen Grenzen: Ein Replay-Fehler beweist weder einen aktuellen Originaldefekt noch eine funktionsfähige Quellkonfiguration. "
        )
    instructions += collection_planning_instructions(context)
    if context.get("original_link_corrections"):
        instructions += (
            " original_link_corrections enthält eng begrenzte belegte Korrekturen: Ein als eigener Domainname beschrifteter Link "
            "führt auf /undefined oder /null und wurde dort tatsächlich mit HTTP404/410 erfasst. Die unveränderte Rohquelle bleibt erhalten. "
            "Plane für diese konkreten Originalpositionen REVISE zum gesicherten Homepageziel unter target, bei unveränderter Beschriftung. "
            "Prüfe Adresse, ursprünglichen Fehlerstatus, Herkunft und erreichbares lokales Ziel; andere defekte Links sind nicht freigegeben. "
        )
    if context.get("removable_empty_links"):
        instructions += (
            " removable_empty_links enthält ausschließlich in Desktop und Mobil belegte leere, unbeschriftete Bildlinks ohne Bedienfläche. "
            "Diese konkreten Link- und Elementpositionen dürfen gemeinsam mit OMIT entfallen, wenn du die Verbesserung begründest. "
            "Alle anderen Informationen, Bilder und Funktionen bleiben erforderlich. Dokumentiere den Originaldefekt mit seinen evidence-Kennungen. "
            "Prüfe für die zugehörige Originalfunktion die Abwesenheit des nutzlosen Links nach Desktop-/Mobilwechsel; erfinde keine Bildansicht. "
        )
    if context.get("panorama_facts"):
        instructions += (
            " panorama_facts enthält direkt aus den gesicherten Originaltouren berechnete Szenen-, Flächen- und gerichtete Übergangszahlen. "
            "Ein gerichteter Übergang ist genau ein Hotspot mit Szenenziel, keine automatisch ergänzte Rückverbindung. "
            "Verwende ausschließlich diese Zahlen für die zugeordnete Tour oder ausdrücklich die Summe mehrerer Touren. "
            "Widersprechende Mengenangaben in alten Teilplänen sind kein Originalnachweis; korrigiere sie anhand von panorama_facts. "
            "Unterscheide unvergrößerte ORIGINAL_SIZE-Bilder von interaktiven Rundgängen und ihren Einbettungsrahmen. "
            "Bildobergrenzen gelten nicht pauschal für Rundgangsrahmen; deren Flächen besitzen eigene vollständige Medienqualitätsbelege. "
            "Plane Rahmen und eingebetteten Teilplan zusammen anhand der tatsächlichen Komponenten-CSS und Höhenanpassung. "
            "Bei Teilseiten liefert embedded_original_evidence.prepared_materials deren Originalbelege und vorhandene Komponentenquellen. "
            "Ein automatisch für Bild und vollständige Bedienung wachsender Rahmen darf nicht zugleich eine widersprechende starre "
            "historische Maximalhöhe erhalten. Prüfe dies ausdrücklich auch bei Ein-Szenen-Rundgängen ohne Hotspot-Übergänge. "
            "Begründe eine größere responsive Einbettung als REVISE oder eine tatsächlich umsetzbare kompakte Ersatzbedienung als REPLACE. "
            "Alle ursprünglichen Besucheraufgaben bleiben erreichbar; wichtige Bedienelemente dürfen nicht durch Abschneiden oder "
            "versteckte innere Scrollbereiche verloren gehen. Prüfe kleine Hoch- und Querformate sowie den separat geöffneten Rundgang. "
        )
    if context.get("text_delivery"):
        instructions += (
            " text_delivery bindet die tatsächlichen Textabschnitte und Dateigrenzen der Erstgenerierung an diese Planung. "
            "ordered_positions ordnet jede nummerierte text:N:M-Referenz ihrer vollständigen Originalkennung und eigenen Herkunft zu. "
            "Wiederholte Originalvorkommen bleiben getrennt. position_coverage bindet jede TEXT-Position an diese Referenzen, "
            "auch vollständig enthaltene gerenderte Teiltexte; deren Kennung wird nicht als zusätzlicher Absatz dupliziert. "
            "Plane vollständige miteinander verlinkte Inhaltsseiten samt Einstieg, Fortsetzungsüberschriften und durchgehendem Seitenrahmen. "
            "Alle Originalinformationen bleiben erreichbar; verlange nicht zugleich sämtliche langen Texte auf der ersten Datei. "
            "Zusammengehörige kurze Listen bleiben unter ihrer passenden Überschrift vollständig, nicht irreführend getrennt. "
            "Ordne rechtliche Links, Downloads und Besucheraktionen ausdrücklich ihrer sinnvoll erreichbaren Inhaltsseite zu. "
            "Das vollständige Inhaltsverzeichnis steht auf der kanonischen Einstiegsseite. Fortsetzungen behalten den vollständigen Seitenrahmen, "
            "verwenden aber kompakte Links zum vorherigen/nächsten Abschnitt und zurück zum Inhaltsverzeichnis "
            "statt dessen vollständiger Wiederholung. "
            "Alle Abschnitte bleiben vom Einstieg direkt erreichbar. Vermeide wiederholte Navigation, die das Inhaltsbudget aufbraucht. "
            "Prüfe auch Navigation zwischen allen Abschnitten und Rückkehr zum Einstieg. Jeder Abschnitt muss nach Formatierung "
            "in maximum_file_lines und maximum_line_characters passen; content_lines lässt Platz für layout_lines. "
            "Die Abschnittsgrenzen sind eine Textbudgetierung, keine Erlaubnis Informationen, Originalanker oder Funktionen wegzulassen. "
        )
    return instructions + cycle_planning_instructions(context) + navigation_title_instructions(context)
