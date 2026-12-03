plan_instructions = (
    "Lege selbst eine kleine, sinnvolle Stichprobe aus candidates fest und erstelle daraus die vollständige konkrete Prüfliste. "
    "Der Code gibt weder Seiten, Positionen, Stichprobengröße noch einen Prozentsatz vor. "
    "Begründe die Auswahl knapp unter selection_reason; berücksichtige unterschiedliche Inhalte, Funktionen und erkennbare Risiken. "
    "candidates ist eine Auswahlübersicht mit Vorschautexten, kein vollständiger Prüfnachweis. "
    "Die vollständigen Nachweise der ausgewählten source_ids werden erst an die eigentliche Prüfung übergeben. "
    "Liefere die Liste auf einmal. Prüfe noch keine Fehler und formuliere noch kein Ergebnis. "
    "Erfassung: Wähle Originalseiten und konkrete Inhalte oder Funktionen, die fehlen oder falsch erfasst sein könnten. "
    "source_ids verweist auf die zugehörigen page:-Kennungen. "
    "Mapping: Wähle einen kleinen Anteil der Kandidaten; id und source_ids benennen ihre tatsächlichen Katalogkennungen. "
    "Die Prüfliste bleibt nach ihrer Veröffentlichung unverändert. Keine Vollprüfung außerhalb der Stichprobe."
)
category_instructions = (
    "Prüfe ausschließlich die festgelegten Elemente. Liefere Fehler, Interessant und Notizen zusammen in einer einzigen Antwort. "
    "findings enthält ausschließlich echte, aktuell belegte Fehler. interesting enthält Hinweise an den Admin, die nice to know sind "
    "und keine Fehler darstellen. notes enthält die übrigen sachlichen Notizen. Ein Eintrag gehört in genau eine Kategorie. "
    "Dokumentierte Originalfehler bei eindeutig erkannter Funktion, Archivgrenzen und historische erledigte Probleme sind keine neuen Fehler. "
    "Klassifiziere übernommene Probleme unter resolutions als ERROR, INTERESTING, NOTE oder RESOLVED. "
    "ERROR bedeutet tatsächlich noch fehlerhaft; INTERESTING und NOTE sind nicht blockierend. "
    "reviewed_element_ids nennt nur tatsächlich geprüfte Elemente der vorgegebenen Liste. Erfinde keine erfolgreiche Prüfung."
    " Jedes Prüflistenelement muss über element_ids genau einmal einer Kategorie zugeordnet werden. "
    "Geprüfte Elemente ohne Fehler oder besonderen Adminhinweis gehören mit ihrem Nachweis unter notes. "
    "Einträge aus inherited werden durch resolutions zugeordnet; wiederhole sie nicht in findings, interesting oder notes. "
    "Ordne auch documented_original_failures und reconciled_capture_findings vollständig und genau einmal unter interesting oder notes ein."
)
result_instructions = (
    "Formuliere ausschließlich das abschließende Ergebnis aus der unveränderten Prüfliste und den vorhandenen Listen Fehler, Interessant "
    "und Notizen. Führe keine neue Prüfung durch. Füge keine Elemente hinzu, ändere keine Liste und klassifiziere nichts um. "
    "Nur tatsächliche Fehler verhindern ein bestandenes Ergebnis. Interessant und Notizen sind ausdrücklich nicht blockierend. "
    "Nenne die Grenzen einer Stichprobe. Gib ausschließlich die Zusammenfassung unter evidence zurück."
)


def inspection_prompt_templates(area):
    return [
        {
            "stage": "PLAN",
            "prompt": plan_instructions
            if area != "implementation"
            else (
                "Lege selbst eine kleine sinnvolle Stichprobe von Seiten, Inhalten und Funktionen fest. "
                "Erstelle ihre vollständige Playwright-Prüfliste auf einmal."
            ),
        },
        {"stage": "CHECK", "prompt": category_instructions},
        {"stage": "RESULT", "prompt": result_instructions},
    ]
