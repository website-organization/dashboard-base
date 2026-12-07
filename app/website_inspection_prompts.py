from app.website_project_agents import phase_rule_section

plan_instructions = phase_rule_section(4, "PRUEFLISTE")


def inspection_plan_instructions(area):
    own = (
        "Prüfbereich ausschließlich Erfassung. Wähle Originalseiten und konkrete möglicherweise fehlende oder falsche Inhalte. "
        "source_ids nennt ausschließlich vorhandene page:-Kennungen aus candidates. Keine Mapping- oder Umsetzungsaufgaben. "
        if area == "capture"
        else "Prüfbereich ausschließlich Mapping. Wähle einen kleinen Anteil von candidates. id und source_ids nennen die exakten "
        "Katalogkennungen aus candidates. Keine Erfassungsaufgaben, keine page:-Kennungen und keine Umsetzungsprüfung. "
    )
    return plan_instructions + own


category_instructions = phase_rule_section(4, "KATEGORIEN")
result_instructions = phase_rule_section(4, "ERGEBNIS")


def inspection_prompt_templates(area):
    return [
        {
            "stage": "PLAN",
            "prompt": inspection_plan_instructions(area)
            if area != "implementation"
            else (
                "Lege selbst eine kleine sinnvolle Stichprobe von Seiten, Inhalten und Funktionen fest. "
                "Erstelle ihre vollständige Playwright-Prüfliste auf einmal."
            ),
        },
        {"stage": "CHECK", "prompt": category_instructions},
        {"stage": "RESULT", "prompt": result_instructions},
    ]
