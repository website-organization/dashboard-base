import re
import unicodedata


def compact_year_range(match):
    return re.sub(r"\s+", "", match[0]).translate(str.maketrans("–−‐‑", "----"))


def normalized_original_words(text):
    normalized = " ".join(unicodedata.normalize("NFKC", text).split())
    year = r"[12](?:\s*\d){3}"
    normalized = re.sub(rf"\b{year}\s*[-–−‐‑]\s*{year}\b", compact_year_range, normalized)
    return re.sub(r"\b([A-Z][A-Z0-9]{1,15})\s+(?=\d)", r"\1", normalized).casefold()
