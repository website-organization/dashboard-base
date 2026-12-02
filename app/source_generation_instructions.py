from app.source_catalog_instructions import catalog_generation_instructions


def source_generation_instructions(brief):
    instructions = catalog_generation_instructions(brief)
    if brief.get("placement_page_ranges_format"):
        instructions += (
            " original_display.placement_page_ranges gibt dieselben Originalmaße für jede Seite von first_page bis einschließlich last_page an. "
            "Wende auf der jeweiligen Quellseite die zu viewport und Bildposition passende Obergrenze aus measurements an. "
        )
    if brief.get("website_rebuild_plan"):
        instructions += (
            " Setze die gespeicherten seitenübergreifenden Entscheidungen aus website_rebuild_plan in jedem Erstellungsabschnitt um. "
            "Kombiniere sie mit dem jeweiligen Seitenplan für lokale Inhalte, Sprache, Funktionen und Medien. "
        )
    if brief.get("interaction_bindings"):
        instructions += (
            " interaction_bindings enthält konkrete vorbereitete Originalnavigationen und Bilderfolgen mit ihren tatsächlichen Dateien. "
            "Für original_navigation_title zeige dessen text als eigenständigen sichtbaren Menütitel unmittelbar vor dem Mount-Container "
            "der Einstiegsseite. Kennzeichne dieses Element mit data-original-navigation-title. "
            "Importiere mount aus module und rufe mount(container, new URL(root_relative, location.href)) auf. "
            "Jede Bindung besitzt ihren eigenen mount_selector. Navigation erhält alle ursprünglichen Ziele, Hierarchien, Sprachen und Flaggen. "
            "Bilderfolgen erhalten alle tatsächlich angeklickten Zustände mit ihren eigenen begrenzten Originalbildern und Startparametern. "
            "Mehrere Seiten verwenden dieselben unveränderten Module; kopiere oder erfinde keine zusätzlichen Initialisierungsskripte. "
            "Erhalte die ursprünglichen Texte und Links zusätzlich als sinnvollen statischen Fallback innerhalb des Mount-Containers. "
            "Navigation benötigt darin für jedes language_targets-Ziel genau einen echten Link mit data-source-language gleich seiner "
            "Sprachkennung. language_targets ist relativ zur eigenen HTML-Datei; übernimm diese href-Werte ohne zusätzlichen Pfadpräfix. "
            "Der gemeinsame Baustein liest sie vor dem Start aus diesem eigenen HTML. "
            "Für jedes image_alternatives-Bild steht darin genau ein lokales img mit data-source-slide-image gleich path. "
            "Sein alt übernimmt die kurze konkrete freigegebene Bildbeschreibung. Ein eigener figcaption mit "
            "data-source-slide-information gleich path enthält alle vollständigen freigegebenen lesbaren Besucherbotschaften als HTML. "
            "Keine leeren oder erfundenen Alternativtexte; beschrifte keine Banner nur mit Bildnummer oder Dateiname. "
            "Die Komponente übernimmt diese eigenen Texte in aufklappbare Bildinformationen und weist fehlende oder fremde Zuordnungen ab. "
            "Die Komponente ersetzt diesen Fallback beim Start vollständig und stellt ihn beim Entfernen wieder her. "
            "decisions dokumentiert insbesondere abweichende Dokument-/Navigationssprachen, ohne Originalinformationen zu verwerfen. "
        )
    instructions += (
        " HTML-title bleibt höchstens70 Zeichen lang; vollständige fachliche Überschriften bleiben im sichtbaren Seiteninhalt erhalten. "
        "Jede Seite hat einen eindeutigen Hauptbereich; mehrere main-Landmarks benötigen unterschiedliche zugängliche Namen. "
        "Textreferenzen stehen einzeln auf einer vollständigen Zeile in p, h1-h6, li, span, strong oder em, kompakt auch a, td oder th. "
        "Kompakte Tabellenzellen mit einem Text direkt als <td>{{text:0:0}}</td> schreiben; Kopfzellen dürfen scope tragen. "
        "Bei compact_text_wrappers dürfen Anker href, target, rel und download tragen; längere Attribute erweitern Text auf eigene Zeilen. "
        "Plane deren zusätzliche Zeilen innerhalb150 Zeilen. Andere Text-Taghüllen bleiben höchstens60 Zeichen lang; onclick bleibt verboten. "
        "Satzzeichen stehen unmittelbar an ihren zugehörigen Link- oder Textinhalten; keine einzelnen Kommas oder Punkte als Absatz ausgeben. "
    )
    if brief.get("shared_component_contracts"):
        instructions += (
            " shared_component_contracts enthält unveränderten aktuell geprüften gemeinsamen TypeScript-Code und seine Schnittstellentypen. "
            "Verwende ausschließlich diese konkreten Aufrufe und Eigenschaftsnamen; keine Optionen aus ähnlichen Bibliotheken erfinden. "
            "Die Dateien bleiben außerhalb deiner Website unverändert; importiere ihre öffentlichen Funktionen über korrekte relative Pfade. "
        )
    if any(page.get("navigation_form_hints") for page in brief.get("original_website", {}).get("pages", [])):
        instructions += (
            " navigation_form_hints enthält unveränderte Original-Linkziele als optionale GET-Navigation für lange URLs. "
            "Falls du dafür ein Formular benötigst, übernimm action und ordered_hidden_fields exakt in Reihenfolge mit ihren decodierten Werten. "
            "Ein Pluszeichen in der URL kann ein Leerzeichen codieren: Kopiere deshalb die Feldwerte aus den Hinweisen, nicht aus der rohen URL. "
            "Erhalte wiederholte und leere Parameter. Keine neuen Formulare oder zusätzlichen Felder erfinden. "
        )
    if brief.get("text_constant_policy") == 1:
        instructions += (
            " text_constant_policy=1: {{text:Seitenindex:Textindex}} bleibt als kurze Referenz im HTML-Quelltext. "
            "Der Runner extrahiert unveränderte Originaltexte in begrenzte JSON-Konstantendateien unter source-texts/. "
            "Der Build setzt sie HTML-sicher in die fertige Seite ein, ohne JavaScript oder nachträgliches Nachladen. "
            "Bei vielen gleichartigen Absätzen verwende eine eigene Zeile {{paragraphs:Seitenindex:start:end}} (end exklusiv). "
            "Sie erzeugt je Originalabsatz ein p-Element; {{items:Seitenindex:start:end}} erzeugt li-Elemente innerhalb deiner ul/ol-Liste. "
            "Gruppiere nur passende zusammenhängende Absätze. Überschriften, besondere Links und Anker weiterhin einzeln gestalten. "
            "Alle Absätze gehören unter die eine kanonische Seiten-URL. Keine Fortsetzungsseiten allein wegen langer Texte erstellen. "
            "Erhalte semantische Überschriften, Absätze, Listen, Anker und bestehende Funktionen. source-texts/ nicht selbst bearbeiten. "
            "Die Dateigrenze gilt für kurze Referenzen und Quelldateien, nicht für den beim Build eingesetzten Gesamttext. "
        )
    if brief.get("text_section_policy") == 3 and brief.get("text_constant_policy") != 1:
        instructions += (
            " text_section_policy=3 budgetiert kurze vollständige Elementzeilen; lange Texte bleiben unverändert und umbrechen weiter. "
            "text_section_budget nennt pro Seite das Textbudget und den verbleibenden Platz für vollständig formatierten Kopf, Navigation, "
            "Seitenleiste und Footer. Plane deren Prettier-Zeilen, nicht die kürzere ungeformatierte Ausgabe. "
            "Zusammengehörige kurze Listen vollständig unter ihrer richtigen Überschrift erhalten, nicht mitten in einer Liste aufteilen. "
            "Vollständige Inhaltsverzeichnisse nur auf der kanonischen Einstiegsseite ausgeben. Auf Fortsetzungen genügen kurze Links zum "
            "vorherigen/nächsten Abschnitt und zurück zum Inhaltsverzeichnis. Vollständigen geplanten Seitenrahmen und sämtliche Inhalte erhalten. "
        )
    if any(page.get("rebuild_plan") for page in brief.get("original_website", {}).get("pages", [])):
        instructions += (
            " rebuild_plan enthält den gespeicherten Nachbauplan dieser Originalseite samt begründeten Abweichungen. "
            "Setze Gruppenentscheidungen, Einzelabweichungen, Funktionsmethoden und Abnahmekriterien vollständig um. "
            "Übernimm konkret geplante sichtbare Erläuterungen unmittelbar am zugehörigen Bedienelement und auf allen vorgesehenen Breiten. "
            "Erhalte auch konkret geplante Farbverläufe, Kontraste und Gestaltungselemente; ersetze sie nicht durch ein beliebiges Standarddesign. "
            "Gemeinsame Styles dürfen abweichende Größen oder Layouts einzelner Seitenpläne nicht überschreiben; kapsle solche Unterschiede. "
            "Fachlich begründete zusätzliche Seiten behalten den geplanten Seitenrahmen und eine eigene verständliche Überschrift. "
            "Eine im Plan vorgesehene Seitenleiste bleibt auch auf zugehörigen Seiten vollständig vorhanden und mobil erreichbar. "
            "Geplante Inhaltsverzeichnisse verlinken alle Textabschnitte; vorgesehene Linklisten erhalten einzeln gegliederte Einträge. "
            "overridden_positions und source_findings enthalten die zugehörigen gesicherten Originalwerte mit Herkunftsstellen. "
            "Im Originalbestand ergänzte gerenderte Menütexte, Linkziele und Bedienelemente sind ebenfalls vollständig zu erhalten. "
            "Erhalte ursprüngliche Selbstverweise bei Bedarf als aktive Navigationslinks mit aria-current statt als reine Text-Spans. "
            "Wenn ein geplanter Startlink sinnvoll direkt zu einem Seitenabschnitt führt, bleibt dessen Verbesserung erhalten; "
            "das ursprüngliche Seitenziel kann zusätzlich über den passenden aktiven Navigationslink erreichbar bleiben. "
        )
        if brief.get("validation_feedback") and not brief.get("generation_batch"):
            instructions += (
                " Bei dieser Korrektur haben freigegebene Inhaltszuordnung und Abnahmekriterien Vorrang vor früheren text_sections-Budgets. "
                "Führe unnötig getrennte kurze Inhaltsgruppen vollständig auf ihrer geplanten Hauptseite zusammen. "
                "Überflüssige Fortsetzungsseiten dürfen nach vollständiger Übernahme entfallen; korrigiere ihre Links und erhalte alle Inhalte. "
            )
    if brief.get("panorama_bindings"):
        instructions += (
            "Vorbereitete Informationsseiten dienen als vollständiger statischer Fallback innerhalb des Rundgangscontainers, ohne zweites main. "
            "Die Komponente übernimmt die gebundenen Kontakt-/Herkunftsinformationen in ihre eigenen schließbaren Dialoge. "
            "Befolge die geplante Zuordnung; füge diese Dialoginhalte nicht zusätzlich dauerhaft vor oder unter dem Viewer an. "
        )
    if any(page.get("embedded_maps") for page in brief.get("original_website", {}).get("pages", [])):
        instructions += (
            " embedded_maps enthält gesicherte Originalkarten mit allen Datenebenen, Standortobjekten, Koordinaten und Kontaktinformationen. "
            "Erhalte die exakte Original-iframe-URL aus frame_url samt Besucherfunktionen; keine allgemeine Einzelstandortkarte einsetzen. "
            "Übernimm keine Bearbeitungs-, Verwaltungs- oder API-Zugänge aus der öffentlichen Konfiguration in eigene Funktionen. "
            "Die Karte erst nach einer beschrifteten Aktivierung laden; ihr Rahmen muss auf Desktop und Mobil bedienbar sein. "
            "Standorte, Popupinformationen, Suche, Verschieben, Zoom, Ebenen und vorhandene Vollbildbedienung dürfen nicht ersatzlos fehlen. "
            "embedded_map_assets ordnet Popup-Bilder, Links, Downloads und Einbettungen ihren Standortdaten zu. "
            "Diese bedingten Inhalte vollständig in ihren Karten-Popups erhalten, nicht zusätzlich als Hauptseiteninhalt ausgeben. "
        )
    if brief.get("website_planning_contract"):
        instructions += (
            " website_planning_contract ist der verbindliche Auftrag aus Design, Mapping und Seitenplänen dieser Schleife. "
            "design legt ausschließlich die vorgesehenen Zielseiten und die gemeinsame Gestaltung fest. elements dokumentiert "
            "den Verbleib jeder Originalposition, Notwendigkeit, Behandlung und konkrete Medienplatzierungen. page_plans enthält "
            "die exakte Reihenfolge der Bereiche, Funktionsumsetzungen, Bedienverhalten und Zustände einschließlich Gesamtplan. "
            "Setze diese Vorgaben vollständig um. Erfinde keine zusätzlichen Inhalte oder öffentlichen Seiten, entscheide nicht "
            "neu über Gestaltung oder Zuordnung und verwirf keine eingeplanten Elemente. Die technischen rebuild_plan-Datensätze "
            "sind aus diesen Vorgaben abgeleitet und erlauben keine abweichende Neugestaltung. Geplante begründete Verwerfungen "
            "gelten nur für nachweislich entbehrliche Originalelemente; notwendige Informationen und Besucheraufgaben bleiben erhalten. "
            "Widersprüche bleiben konkrete Befunde für die zuständige Planungsphase der nächsten Schleife."
            " complete_original_website enthält alle Originalseiten mit ihren unveränderten nullbasierten Textreferenzen, "
            "mapped_original_elements löst alle Kennungen des Mappings vollständig auf. Nutze bei zusammengeführten oder "
            "aufgeteilten Seiten die vollständigen zugeordneten Originaldaten, auch wenn sie außerhalb des aktuellen "
            "Originalabschnitts liegen. generation_batch.paths nennt jetzt die tatsächlich vorgesehenen Design-Zielseiten. "
            "page_routes ordnet die Original-URLs ihren geplanten primären Zielseiten zu und verlangt keine zusätzlichen "
            "Originalkopien. Verweise aus text_sections und deren ursprüngliche Aufteilung begründen keine abweichende "
            "Inhaltszuordnung; nutze die Textreferenzen ausschließlich an ihren im Mapping und Seitenplan festgelegten Stellen. "
            "Bei wiederholter Bearbeitung derselben Zielseite immer ihren vollständigen Plan umsetzen und keine bereits "
            "zugeordneten Inhalte einer anderen Originalseite verlieren."
            " Vorbereitete Funktionsmodule sind verfügbare Bausteine. Ihr ursprünglicher page-Pfad verpflichtet nicht zu "
            "einer abweichenden Platzierung. Ausschlaggebend sind die im Mapping zugeordneten Funktionen und ihre konkreten "
            "Seitenpläne; eine dort festgelegte gleichwertige eigene Umsetzung ist zulässig und muss dieselben Besucheraufgaben "
            "und Zustände erfüllen. Die spätere unabhängige Browserprüfung dieser Funktionen bleibt vollständig erforderlich."
            " Bei gemeinsam verwendeten Modulen beziehen sich page und root_relative nur auf die primäre Zielseite. "
            "Berechne den relativen Website-Wurzelpfad für jede tatsächliche Einbindungsseite anhand ihres geplanten Pfads. "
            "Der vorbereitete Katalog unterstützt dafür mount(container, rootRelative)."
        )
    return instructions
