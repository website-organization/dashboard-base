import hashlib
import re

from app.source_panorama_references import literal, panorama_literal

progress_assignment = re.compile(
    r"this\.[A-Za-z_$][\w$]*\.ggUpdateText\s*=\s*function\s*\(\s*\)\s*\{\s*this\.innerHTML\s*=\s*"
    + literal
    + r"\s*\+\s*\(\s*me\.player\.getPercentLoaded\(\s*\)\s*\*\s*100(?:\.0)?\s*\)\.toFixed\(0\)\s*\+\s*['\"]%['\"]\s*;?\s*\}"
)


def panorama_loading_requirement(page):
    tours = page.get("panoramas", [])
    if len(tours) != 1 or tours[0]["initial"] not in {scene["url"] for scene in tours[0]["scenes"]}:
        return None
    candidates = []
    for entry in page.get("scripts", []):
        content, address = entry.get("text"), entry.get("url")
        if not isinstance(content, str) or not isinstance(address, str) or not address.startswith(("https://", "http://")):
            continue
        for match in progress_assignment.finditer(content):
            try:
                prefix = panorama_literal(match[1])
            except (ValueError, SyntaxError):
                continue
            label = prefix.removesuffix(" ")
            if prefix != label + " " or not 1 <= len(label) <= 100 or any(character in label for character in "<>\r\n\x00"):
                continue
            candidates.append({"policy": 1, "label": label, "script_url": address, "script_sha256": hashlib.sha256(content.encode()).hexdigest()})
    return candidates[0] if len(candidates) == 1 else None


def panorama_loading_texts(page):
    requirement = panorama_loading_requirement(page)
    if requirement is None:
        return set()
    pattern = re.escape(requirement["label"]) + r" (?:100|[1-9]?[0-9])%"
    return {value for value in page.get("text", []) if re.fullmatch(pattern, value)}
