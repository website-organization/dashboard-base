incomplete_reading_subject = "Unvollständige inhaltliche Prüfung"


def only_incomplete_reading(review):
    if not isinstance(review, dict) or review.get("uncertain") is not True:
        return False
    findings = review.get("findings", [])
    return bool(findings) and all(finding.get("subject") == incomplete_reading_subject for finding in findings)
