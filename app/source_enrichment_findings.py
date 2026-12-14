enrichment_stages = {"styles", "scripts", "panoramas", "catalogs", "maps"}


def enrichment_failure_classifications(source):
    classifications = {}
    for page in source.get("pages", []):
        for issue in page.get("capture_issues", []):
            if issue["stage"] not in enrichment_stages:
                continue
            message = (page["url"] + ": " + issue["stage"] + ": " + issue["reason"])[:4000]
            documented = issue["kind"] in {"RESOURCE_UNAVAILABLE", "DEPENDENCY_UNAVAILABLE"}
            classifications[message] = "CAPTURE_LIMITATION" if documented else None
    return classifications


def enrichment_finding_classification(message, classifications):
    if not isinstance(message, str):
        return None
    if message in classifications:
        return classifications[message]
    for stage in enrichment_stages:
        _, separator, reason = message.partition(": " + stage + ": ")
        if not separator:
            continue
        resource_error = reason.startswith(
            (
                "Website-",
                "Website ",
                "Verknüpftes Website-",
                "Entpackte Medienantwort ",
                "Zu viele Website-",
                "Öffentliche HTTP-Website ",
                "Private und besondere Netzwerkziele ",
            )
        )
        dependency = reason == "Originalskripte noch nicht vollständig erfasst"
        if stage == "styles" or resource_error or dependency:
            return "CAPTURE_LIMITATION"
    return None
