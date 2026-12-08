import base64
import json
from io import BytesIO
from math import gcd
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

from app.admin_media_references import inspect_media_reference
from app.website_media_access import MediaGoalAccess, media_tools


class AdminMediaAccess(MediaGoalAccess):
    requires_review = False

    def __init__(self, directory, original, observe, variants, task, references=()):
        super().__init__(directory, original, observe, variants)
        self.task = task
        self.references = list(references)

    def tools(self):
        fields = {"variant": {"type": "string"}}
        sharpen = {
            **fields,
            "radius": {"type": "number", "minimum": 0.1, "maximum": 2},
            "percent": {"type": "integer", "minimum": 1, "maximum": 150},
            "threshold": {"type": "integer", "minimum": 0, "maximum": 10},
        }
        tools = [tool for tool in media_tools() if tool["name"] != "review_medium"]
        tools[0]["description"] = "Betrachte Original, zusätzliche Referenz oder Variante; liefert auch die tatsächlichen Pixelmaße."
        return tools + [
            {
                "type": "function",
                "name": name,
                "description": description,
                "inputSchema": {"type": "object", "properties": schema, "required": list(schema), "additionalProperties": False},
            }
            for name, description, schema in (
                ("list_medium_references", "Liste die zusätzlichen Referenzbilder mit Kennung und ursprünglichem Dateipfad.", {}),
                ("list_medium_variants", "Liste alle erzeugten Varianten mit auswählbarer Kennung, Pixelmaßen und Status.", {}),
                ("select_medium", "Wähle die erzeugte Variante zur Einbindung; keine visuelle Bewertung erforderlich.", fields),
                (
                    "prepare_medium",
                    "Erzeuge eine neue Variante im geplanten Format und Seitenverhältnis; danach mit select_medium auswählen.",
                    fields,
                ),
                ("sharpen_medium", "Schärfe Original oder Variante maßvoll nach; das Original bleibt erhalten.", sharpen),
            )
        ]

    def source_path(self, identifier):
        if identifier == "original" and self.original is not None:
            return self.original_view() if self.original.suffix in {".svg", ".svgz"} else self.original
        entry = next((entry for entry in self.variants if entry["id"] == identifier), None)
        if entry is None:
            available = ", ".join(entry["id"] for entry in self.variants) or "noch keine"
            raise ValueError("Unbekannte Medienvariante. Verfügbare Kennungen: " + available + ". Nutze list_medium_variants.")
        return Path(entry["path"])

    def call(self, name, arguments):
        if name == "list_medium_references":
            references = [{"id": entry["id"], "source": entry["source"]} for entry in self.references]
            return [{"type": "inputText", "text": json.dumps(references)}]
        if name == "inspect_medium":
            reference = next((entry for entry in self.references if arguments.get("variant") in {entry["id"], entry["source"]}), None)
            if reference is not None:
                return inspect_media_reference(reference)
        if name == "list_medium_variants":
            variants = [{key: entry.get(key) for key in ("id", "generation_id", "width", "height", "status")} for entry in self.variants]
            return [{"type": "inputText", "text": json.dumps(variants)}]
        identifier = arguments.get("variant")
        entry = next((entry for entry in self.variants if identifier in {entry["id"], entry.get("generation_id"), entry["path"]}), None)
        if entry is not None:
            arguments = {**arguments, "variant": entry["id"]}
        if name == "inspect_medium":
            content = super().call(name, arguments)
            with Image.open(self.source_path(arguments["variant"])) as image:
                metadata = {"variant": arguments["variant"], "width": image.width, "height": image.height, "format": image.format}
            return content + [{"type": "inputText", "text": json.dumps(metadata)}]
        if name == "select_medium" or name == "review_medium" and arguments.get("fulfilled"):
            with Image.open(self.source_path(arguments["variant"])) as image:
                width, height = map(int, self.task["aspect_ratio"].split(":"))
                if image.format != self.task["format"] or image.width * height != image.height * width:
                    raise ValueError("Vor Auswahl mit prepare_medium das geplante Format und Seitenverhältnis herstellen")
        if name == "select_medium":
            entry = next((entry for entry in self.variants if entry["id"] == arguments["variant"]), None)
            if entry is None:
                raise ValueError("Nur erzeugte Varianten können ausgewählt werden")
            entry.update(status="SELECTED")
            self.approved = entry
            self.observe(variants=self.variants, approved=entry)
            return [{"type": "inputText", "text": "Variante zur Einbindung ausgewählt"}]
        if name not in {"prepare_medium", "sharpen_medium"}:
            return super().call(name, arguments)
        with Image.open(self.source_path(arguments["variant"])) as source:
            if getattr(source, "is_animated", False):
                raise ValueError("Animierte Originale nicht durch Einzelbilder ersetzen")
            image = ImageOps.exif_transpose(source)
            transparent = "A" in image.getbands() or "transparency" in image.info
            image = image.convert("RGBA" if transparent else "RGB")
            if name == "sharpen_medium":
                radius, percent, threshold = (arguments[key] for key in ("radius", "percent", "threshold"))
                if type(radius) not in {int, float} or not 0.1 <= radius <= 2:
                    raise ValueError("Ungültiger Schärfungsradius")
                if type(percent) is not int or not 1 <= percent <= 150 or type(threshold) is not int or not 0 <= threshold <= 10:
                    raise ValueError("Ungültige Schärfungseinstellungen")
                alpha = image.getchannel("A") if transparent else None
                image = image.convert("RGB").filter(ImageFilter.UnsharpMask(radius=radius, percent=percent, threshold=threshold))
                if alpha is not None:
                    image.putalpha(alpha)
            else:
                width, height = map(int, self.task["aspect_ratio"].split(":"))
                divisor = gcd(width, height)
                width, height = width // divisor, height // divisor
                scale = max(1, min(image.width // width, image.height // height))
                size = width * scale, height * scale
                image = ImageOps.fit(image, size)
            kind = self.task["format"]
            if transparent and kind == "JPEG":
                raise ValueError("Transparente Medien als PNG oder WebP planen; keine Transparenz stillschweigend entfernen")
            output = BytesIO()
            options = {"lossless": True} if kind == "WEBP" else {"quality": 95, "subsampling": 0} if kind == "JPEG" else {}
            image.save(output, format=kind, **options)
        self.generated({"status": "completed", "result": base64.b64encode(output.getvalue()).decode()})
        return [{"type": "inputText", "text": "Neue Variante " + self.variants[-1]["id"] + "; mit select_medium zur Einbindung auswählen."}]
