import hashlib
import json
import os
from io import BytesIO
from pathlib import Path
from runpy import run_path

from PIL import Image, ImageDraw

helpers = run_path(str(Path(__file__).with_name("source_image_data.py")))
private_image_bytes = helpers["private_image_bytes"]
source_image_entry = helpers["source_image_entry"]
source_image_crop = helpers["source_image_crop"]


class SourceImageCatalogue:
    def __init__(self, root, metadata):
        self.root, self.count = root, metadata.get("count")
        if metadata.get("directory") != "source-images" or type(self.count) is not int or self.count < 1:
            raise ValueError("Bildkatalog benötigt eigene vollständige Referenzen")
        self.directory = root / "source-images"
        metadata = self.directory.lstat()
        if self.directory.is_symlink() or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o777 != 0o700:
            raise ValueError("Bildkatalog benötigt seinen privaten eigenen Ordner")

    def entry(self, index):
        if type(index) is not int or not 0 <= index < self.count:
            raise ValueError("Originalbild gehört nicht zum eigenen Katalog")
        entry = json.loads(private_image_bytes(self.directory / f"{index}.json", 1024 * 1024))
        if entry.get("index") != index or entry.get("image") != index or type(entry.get("bytes")) is not int or entry["bytes"] < 1:
            raise ValueError("Originalbild benötigt seine eigene Katalogkennung")
        path = entry.get("path")
        if not isinstance(path, str) or Path(path).name != path:
            raise ValueError("Originalbild benötigt seinen eigenen Katalogpfad")
        return entry

    def content(self, entry):
        path = self.root / entry["path"]
        actual = source_image_entry(entry["index"], path, self.root, entry["bytes"])
        if any(entry.get(key) != value for key, value in actual.items()):
            raise ValueError("Katalogbild stimmt nicht mit seinem Original überein")
        return private_image_bytes(path, entry["bytes"])

    def listing(self, arguments, maximum=16):
        if not isinstance(arguments, dict) or set(arguments) - {"offset", "limit"}:
            raise ValueError("Bildkatalog benötigt eigene begrenzte Seiten")
        offset, limit = arguments.get("offset", 0), arguments.get("limit", maximum)
        if type(offset) is not int or type(limit) is not int or not 0 <= offset <= self.count or not 1 <= limit <= maximum:
            raise ValueError("Bildkatalogseite liegt außerhalb ihres eigenen Umfangs")
        end = min(offset + limit, self.count)
        return {"total": self.count, "next_offset": end if end < self.count else None, "images": [self.entry(i) for i in range(offset, end)]}

    def render(self, arguments):
        if "image" in arguments:
            entry = self.entry(arguments["image"])
            return source_image_crop(entry, self.content(entry), arguments)
        listing = self.listing(arguments, 12)
        entries = listing["images"]
        if not entries:
            raise ValueError("Bildübersicht benötigt eine nicht leere Katalogseite")
        sheet = Image.new("RGB", (1200, max(1, (len(entries) + 2) // 3) * 250), "#dddddd")
        drawing = ImageDraw.Draw(sheet)
        for position, entry in enumerate(entries):
            with Image.open(BytesIO(self.content(entry))) as image:
                preview = image.convert("RGBA")
                preview.thumbnail((384, 218), Image.Resampling.LANCZOS)
            left, top = position % 3 * 400 + 8, position // 3 * 250 + 26
            sheet.paste(preview, (left, top), preview)
            drawing.text((left, top - 20), f"Bild {entry['image']} | {entry['width']} x {entry['height']}", fill="black")
        output = BytesIO()
        sheet.save(output, format="PNG")
        content = output.getvalue()
        proof = {"overview": arguments, **listing, "png_sha256": hashlib.sha256(content).hexdigest()}
        return content, proof

    def tools(self):
        result = []
        for name, maximum, description in (
            ("list_source_images", 16, "List a page of original image metadata, origins and stable image IDs. No original bytes are attached."),
            ("inspect_source_images", 12, "View a page of labeled image previews. Use next_offset for further pages; originals remain unchanged."),
        ):
            properties = {"offset": {"type": "integer", "minimum": 0}, "limit": {"type": "integer", "minimum": 1, "maximum": maximum}}
            result.append(
                {
                    "name": name,
                    "description": description,
                    "inputSchema": {"type": "object", "properties": properties, "additionalProperties": False},
                    "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
                }
            )
        return result
