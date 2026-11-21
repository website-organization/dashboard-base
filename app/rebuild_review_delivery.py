incomplete_reading_subject = "Unvollständige inhaltliche Prüfung"

review_delivery_instructions = (
    " Wenn eine Werkzeugantwort gekürzt erscheint, lies die betroffenen Dokumentbereiche gezielt mit kleineren überlappungsfreien Abrufen "
    "vollständig nach. Wenn ausschließlich das eigene Lesen oder Auswerten der Originalbelege unvollständig blieb, verwende als einzigen "
    f"findings.subject genau „{incomplete_reading_subject}“. Benenne die ungelesenen Belege. Jeder tatsächlich festgestellte Planmangel "
    "erhält einen eigenen konkreten Befund. Eine unvollständige Prüfung bleibt offen."
)


def only_incomplete_reading(review):
    if not isinstance(review, dict) or review.get("uncertain") is not True:
        return False
    findings = review.get("findings", [])
    return bool(findings) and all(finding.get("subject") == incomplete_reading_subject for finding in findings)


def incomplete_reading_feedback(record):
    for prior in record.get("previous_attempts", []):
        if prior["plan_sha256"] == record["plan_sha256"] and only_incomplete_reading(prior["review"]):
            return {"incomplete_reading": prior["review"]["findings"]}
    return {}
