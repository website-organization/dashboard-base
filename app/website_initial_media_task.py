from math import gcd

from PIL import Image

from app.website_media_view import original_media_view


def initial_media_task(task, original, directory):
    ratio = "1:1"
    if original is not None:
        with Image.open(original_media_view(original, directory)) as image:
            width, height = image.size
            divisor = gcd(width, height)
            ratio = f"{width // divisor}:{height // divisor}"
    instructions = [order["instruction"] + "\nErwartetes Ergebnis: " + order["expected_result"] for order in task["orders"]]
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
