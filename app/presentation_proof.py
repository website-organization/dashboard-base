import re

from app.presentation_assessment import validated_presentation_assessment


def presentation_view(value, paths, attested=False):
    if not isinstance(value, list) or len(value) != len(paths) or not paths or len(paths) > 32:
        raise ValueError("Darstellungsnachweis benötigt sämtliche eigenen Zielseiten")
    observed, files, total = [], set(), 0
    for page in value:
        if not isinstance(page, dict) or set(page) not in [
            {"path", "height", "viewport_height", "tiles"},
            {"path", "height", "viewport_height", "tiles", "review"},
        ]:
            raise ValueError("Darstellungsnachweis benötigt vollständige tatsächliche Seitengeometrie")
        height, viewport = page["height"], page["viewport_height"]
        if type(height) is not int or not 1000 <= height <= 24000 or type(viewport) is not int or viewport != 1000:
            raise ValueError("Darstellungsnachweis besitzt keine gültige Messfläche")
        tiles = page["tiles"]
        if not isinstance(tiles, list) or not 1 <= len(tiles) <= 32:
            raise ValueError("Darstellungsnachweis benötigt begrenzte vollständige Bildabschnitte")
        bottom, previous = 0, -1
        for tile in tiles:
            if not isinstance(tile, dict) or set(tile) != {"top", "image"} or type(tile["top"]) is not int:
                raise ValueError("Darstellungsnachweis besitzt keinen eindeutigen Bildabschnitt")
            top, image = tile["top"], tile["image"]
            if not 0 <= top <= bottom or top <= previous or top + viewport > height:
                raise ValueError("Darstellungsnachweis besitzt Lücken, doppelte oder fremde Bildabschnitte")
            if not isinstance(image, dict) or set(image) != {"file", "sha256", "bytes"}:
                raise ValueError("Darstellungsnachweis besitzt keinen vollständigen Bildbeleg")
            if not isinstance(image["sha256"], str) or not re.fullmatch(r"[a-f0-9]{64}", image["sha256"]):
                raise ValueError("Darstellungsnachweis besitzt keine Bildprüfsumme")
            if not isinstance(image["file"], str) or not 1 <= len(image["file"]) <= 100 or image["file"] in files:
                raise ValueError("Darstellungsnachweis enthält fremde oder wiederverwendete Bilddateien")
            if type(image["bytes"]) is not int or not 0 < image["bytes"] <= 1048576:
                raise ValueError("Darstellungsnachweis überschreitet die Bildgröße")
            files.add(image["file"])
            total += image["bytes"]
            bottom, previous = top + viewport, top
        if bottom != height:
            raise ValueError("Darstellungsnachweis zeigt nicht die vollständige Seitenhöhe")
        if attested:
            review = page.get("review")
            if not isinstance(review, dict) or "assessment" not in review or not validated_presentation_assessment(review["assessment"]):
                raise ValueError("Vollständige unabhängige visuelle Darstellungsprüfung fehlt")
        observed.append(page["path"])
    if observed != paths or len(set(observed)) != len(paths) or len(files) > 256 or total > 24 * 1024 * 1024:
        raise ValueError("Darstellungsnachweis gehört nicht vollständig zu seinen begrenzten eigenen Seiten")
    return value
