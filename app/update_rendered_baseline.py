from app.source_document import SourceDocument


def rendered_update_document(html, origin, path):
    if not isinstance(html, str) or not 0 < len(html.encode()) <= 1048576:
        raise ValueError("Gerenderte Update-Ausgangsseite benötigt begrenztes vollständiges HTML")
    parser = SourceDocument("https://website.invalid/" + path, include_hidden=False)
    parser.feed(html)
    parser.close()

    def normalize(value):
        if isinstance(value, str) and value.startswith(origin + "/"):
            return "https://website.invalid/" + value[len(origin) + 1 :]
        if isinstance(value, list):
            return [normalize(entry) for entry in value]
        if isinstance(value, dict):
            return {key: normalize(entry) for key, entry in value.items()}
        return value

    return normalize(parser.document())
