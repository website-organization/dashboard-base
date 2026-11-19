import unicodedata


def normalized_text(value):
    return " ".join(unicodedata.normalize("NFKC", value).split())
