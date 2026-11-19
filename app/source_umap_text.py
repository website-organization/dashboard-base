import re


def umap_text(value, properties):
    if not isinstance(value, str) or len(value) > 131072:
        raise ValueError("Originalkarte benötigt begrenzten tatsächlich erfassten Text")
    parts, length, start = [], 0, 0
    for match in re.finditer(r"\{([^{}]+)\}", value):
        item = properties.get(match[1])
        replacement = str(item) if isinstance(item, (str, int, float)) and not isinstance(item, bool) else match[0]
        prefix = value[start : match.start()]
        length += len(prefix) + len(replacement)
        if length > 131072:
            raise ValueError("Originale Kartenplatzhalter überschreiten ihre begrenzte Textmenge")
        parts.extend([prefix, replacement])
        start = match.end()
    if length + len(value) - start > 131072:
        raise ValueError("Originale Kartenplatzhalter überschreiten ihre begrenzte Textmenge")
    return "".join([*parts, value[start:]])
