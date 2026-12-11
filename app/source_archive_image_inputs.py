from app.media_process import MediaUnavailable


def archived_image_input(archived, responses, request):
    url, optional, recovery, *empty_fallback = request
    if url in archived:
        value = archived[url]
        if isinstance(value, Exception):
            raise value
        if value[0].get("source_unavailable") and empty_fallback != [True]:
            if optional:
                return url, None
            raise MediaUnavailable("Gesichertes Originalbild meldet einen nicht genehmigten leeren Bildausfall")
        return url, value
    response = responses.get(url, {})
    if response.get("status") != "UNAVAILABLE":
        raise MediaUnavailable("Originalbild fehlt im Erfassungsarchiv; die nächste Erfassung muss es sichern: " + url)
    status = response.get("http_status")
    if status in {404, 410} and recovery:
        value = archived.get(recovery["url"])
        if isinstance(value, Exception):
            raise value
        if value is None or value[0].get("source_unavailable"):
            raise MediaUnavailable("Deklarierte CMS-Ersatzquelle fehlt als Bild im Erfassungsarchiv")
        metadata, content = value
        if metadata["final_url"] != recovery["url"] or not metadata["content_type"].startswith("image/"):
            raise MediaUnavailable("Gesicherte CMS-Ersatzquelle besitzt keine unveränderte Bildantwort ihrer deklarierten Adresse")
        evidence = {**recovery, "original_url": url, "original_status": status, "sha256": metadata["sha256"], "bytes": len(content)}
        return url, ({**metadata, "source_recovery": evidence}, content)
    if optional or status in {404, 410}:
        raise MediaUnavailable("Originalbild nicht verfügbar: " + str(response.get("reason", url)))
    raise MediaUnavailable("Erfasstes Originalbild ist nicht verfügbar: " + str(response.get("reason", url)))
