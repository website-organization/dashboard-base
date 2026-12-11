import re
from math import gcd

from PIL import Image

from app.website_media_view import original_media_view


def initial_media_task(task, original, directory):
    ratio = "1:1"
    if original is not None:
        with Image.open(original_media_view(original, directory)) as image:
            width, height = image.size
            instruction = " ".join(order["instruction"] for order in task["orders"] if not order.get("derive_from"))
            box = re.search(r"box\s*=\s*\[\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\]", instruction)
            if box:
                left, top, cropped_width, cropped_height = map(int, box.groups())
                if 0 < cropped_width <= width - left and 0 < cropped_height <= height - top:
                    width, height = cropped_width, cropped_height
            divisor = gcd(width, height)
            ratio = f"{width // divisor}:{height // divisor}"
    instructions = [
        order["instruction"] + "\nErwartetes Ergebnis: " + order["expected_result"] for order in task["orders"] if not order.get("derive_from")
    ] or ["Verbessere dieses vollständige Original einmal. Zugehörige Vorschauen leitet der Runner automatisch daraus ab."]
    if any(order.get("action", "ENHANCE") == "ENHANCE" for order in task["orders"]):
        instructions.append(
            "Ziel sind sichtbar höhere Schärfe und mindestens Full-HD-Auflösung also mindestens 2073600 echte Pixel pro Bild. "
            "Erhalte das Seitenverhältnis. Motiv, Identität und Bildaussage müssen erhalten bleiben. "
            "Führe die KI-Schärfung und Hochskalierung mit dem Bildgenerierungswerkzeug aus."
        )
    favicon = any(order["original_reference"] == "favicon" for order in task["orders"])
    return {
        "id": task["id"],
        "title": "Favicon" if favicon else task["original"]["path"],
        "source": task["original"]["path"] or None,
        "format": "PNG",
        "aspect_ratio": ratio,
        "prompt": "\n".join(instructions),
    }
