import base64
import hashlib
from copy import deepcopy
from io import BytesIO
from pathlib import Path

from PIL import Image

from app.build_artifact_files import write_artifact_file
from app.website_media_view import original_media_view


def media_tools():
    text = {"type": "string"}
    definitions = [
        ("inspect_medium", "Betrachte das Original oder eine gespeicherte Variante als Bild.", {"variant": text}),
        (
            "review_medium",
            "Bewerte eine tatsächlich betrachtete Variante gegen die vollständige Vorgabe; nur erfüllte Varianten freigeben.",
            {"variant": text, "fulfilled": {"type": "boolean"}, "review": text},
        ),
    ]
    return [
        {
            "type": "function",
            "name": name,
            "description": description,
            "inputSchema": {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False},
        }
        for name, description, fields in definitions
    ]


class MediaGoalAccess:
    def __init__(self, directory, original, observe, variants=()):
        self.directory, self.original, self.observe = directory, original, observe
        self.variants, self.inspected, self.approved = deepcopy(list(variants)), set(), None
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)

    def original_view(self):
        if self.original is None:
            raise ValueError("Dieser Medienauftrag erstellt ein neues Bild ohne Originalreferenz")
        return original_media_view(self.original, self.directory)

    def generated(self, item):
        if item.get("status") != "completed":
            raise ValueError("Bildgenerierung fehlgeschlagen: " + str(item.get("failure") or item.get("status")))
        if item.get("result"):
            content = base64.b64decode(item["result"], validate=True)
        elif item.get("savedPath"):
            path = Path(item["savedPath"])
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 20 * 1024 * 1024:
                raise ValueError("Ungültige Bildwerkzeug-Ausgabe")
            content = path.read_bytes()
        else:
            raise ValueError("Bildwerkzeug lieferte keine abrufbaren Bildbytes")
        if len(content) > 20 * 1024 * 1024:
            raise ValueError("Bildwerkzeug-Ausgabe überschreitet 20 MiB")
        with Image.open(BytesIO(content)) as image:
            image.load()
            width, height = image.size
            extension = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}.get(image.format)
        if not extension:
            raise ValueError("Bildwerkzeug muss PNG, JPEG oder WebP liefern")
        identifier = str(len(self.variants) + 1)
        path = self.directory / ("variante_" + identifier + extension)
        write_artifact_file(path, content)
        record = {
            "id": identifier,
            "path": str(path),
            "sha256": hashlib.sha256(content).hexdigest(),
            "width": width,
            "height": height,
            "generation_id": item.get("generationId"),
            "instruction": item.get("revisedPrompt"),
            "status": "UNREVIEWED" if getattr(self, "requires_review", True) else "GENERATED",
        }
        self.variants.append(record)
        self.approved = None
        self.observe(variants=self.variants)
        return record

    def call(self, name, arguments):
        identifier = arguments["variant"]
        entry = next((entry for entry in self.variants if entry["id"] == identifier), None)
        if name == "inspect_medium":
            path = self.original_view() if identifier == "original" else Path(entry["path"]) if entry else None
            if path is None:
                raise ValueError("Unbekannte Medienvariante")
            with Image.open(path) as image:
                image.thumbnail((1600, 1600))
                output = BytesIO()
                transparent = "A" in image.getbands() or "transparency" in image.info
                if transparent:
                    image.convert("RGBA").save(output, format="PNG")
                else:
                    image.convert("RGB").save(output, format="JPEG", quality=90)
            self.inspected.add(identifier)
            kind = "image/png" if transparent else "image/jpeg"
            return [{"type": "inputImage", "imageUrl": "data:" + kind + ";base64," + base64.b64encode(output.getvalue()).decode()}]
        if name != "review_medium" or entry is None:
            raise ValueError("Unbekanntes Medienwerkzeug oder unbekannte Variante")
        if identifier not in self.inspected or self.original is not None and "original" not in self.inspected or not arguments["review"].strip():
            required = "Original und Variante" if self.original is not None else "Variante"
            raise ValueError("Vor der Bewertung " + required + " tatsächlich betrachten und konkrete Begründung angeben")
        entry.update(status="APPROVED" if arguments["fulfilled"] else "REWORK", review=arguments["review"])
        self.approved = entry if arguments["fulfilled"] else None
        self.observe(variants=self.variants, approved=self.approved)
        return [{"type": "inputText", "text": "Variante freigegeben" if self.approved else "Variante erneut überarbeiten"}]
