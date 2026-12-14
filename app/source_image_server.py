import base64
import json
import os
import stat
from pathlib import Path
from runpy import run_path

image_helpers = run_path(str(Path(__file__).with_name("source_image_data.py")))
private_image_bytes = image_helpers["private_image_bytes"]
source_image_entry = image_helpers["source_image_entry"]
source_image_crop = image_helpers["source_image_crop"]
source_image_limits = image_helpers["source_image_limits"]
SourceImageCatalogue = run_path(str(Path(__file__).with_name("source_image_catalogue.py")))["SourceImageCatalogue"]


class SourceImageReader:
    def __init__(self, manifest_path):
        self.root = manifest_path.parent
        metadata = self.root.lstat()
        if not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.geteuid() or stat.S_IMODE(metadata.st_mode) != 0o700:
            raise ValueError("Originalbilder benötigen ihren privaten eigenen Auftragsordner")
        manifest = json.loads(private_image_bytes(manifest_path, 1048576))
        self.catalogue = SourceImageCatalogue(self.root, manifest["image_catalogue"]) if "image_catalogue" in manifest else None
        count, maximum_bytes, self.maximum_inspections = source_image_limits(bool(self.catalogue) or manifest.get("image_collection") is True)
        self.images, self.audit = manifest.get("images", []), self.root / "source-image-inspections.jsonl"
        if not isinstance(self.images, list) or len(self.images) > count:
            raise ValueError("Originalbildprüfung überschreitet ihre Anzahl eigener Referenzen")
        for index, entry in enumerate(self.images):
            fields = ["index", "bytes", "width", "height", "frames"]
            if not isinstance(entry, dict) or any(type(entry.get(key)) is not int for key in fields):
                raise ValueError("Originalbild benötigt seine vollständigen eigenen Metadaten")
            if not isinstance(entry.get("path"), str) or entry != source_image_entry(index, self.root / entry["path"], self.root):
                raise ValueError("Originalbild stimmt nicht mit seinen gebundenen Bytes überein")
        if sum(entry["bytes"] for entry in self.images) > maximum_bytes:
            raise ValueError("Originalbildprüfung überschreitet ihre Eingabegrenze")

    def tools(self):
        if not self.images and not self.catalogue:
            return []
        properties = {
            "image": {"type": "integer", "minimum": 0, "maximum": (self.catalogue.count if self.catalogue else len(self.images)) - 1},
            "box": {"type": "array", "items": {"type": "integer", "minimum": 0}, "minItems": 4, "maxItems": 4},
            "rotation": {"type": "integer", "enum": [0, 90, 180, 270], "default": 0},
            "scale": {"type": "integer", "minimum": 1, "maximum": 4, "default": 1},
            "frame": {"type": "integer", "minimum": 0, "default": 0},
            "faint_text": {"type": "boolean", "default": False, "description": "Optional grayscale contrast around the crop's median luminance."},
        }
        return [
            *(self.catalogue.tools() if self.catalogue else []),
            {
                "name": "inspect_source_image",
                "description": "Inspect only a bound own image: box=[left,top,width,height], rotation counterclockwise, nearest scale1..4.",
                "inputSchema": {"type": "object", "properties": properties, "required": ["image", "box"], "additionalProperties": False},
                "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
            },
        ]

    def call(self, name, arguments):
        if name == "list_source_images" and self.catalogue:
            return [{"type": "text", "text": json.dumps(self.catalogue.listing(arguments))}]
        if name == "inspect_source_images" and (not self.catalogue or not isinstance(arguments, dict) or "image" in arguments):
            raise ValueError("Bildübersicht benötigt eigene Katalogparameter")
        return self.inspect(arguments)

    def render(self, arguments):
        if self.catalogue and isinstance(arguments, dict):
            return self.catalogue.render(arguments)
        index = arguments.get("image") if isinstance(arguments, dict) else None
        if type(index) is not int or not 0 <= index < len(self.images):
            raise ValueError("Originalbild gehört nicht zum eigenen Manifest")
        entry = self.images[index]
        return source_image_crop(entry, private_image_bytes(self.root / entry["path"], entry["bytes"]), arguments)

    def inspect(self, arguments):
        if self.audit.exists() and len(private_image_bytes(self.audit, 4 * 1024 * 1024).splitlines()) >= self.maximum_inspections:
            raise ValueError("Originalbildprüfung überschreitet ihre begrenzte Anzahl")
        content, proof = self.render(arguments)
        descriptor = os.open(self.audit, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        with os.fdopen(descriptor, "a") as stream:
            metadata = os.fstat(stream.fileno())
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid() or stat.S_IMODE(metadata.st_mode) != 0o600:
                raise ValueError("Bildprüfnachweis benötigt seine geschützte eigene Datei")
            if metadata.st_size > 4 * 1024 * 1024:
                raise ValueError("Bildprüfnachweis überschreitet seinen begrenzten Umfang")
            stream.write(json.dumps(proof) + "\n")
        return [{"type": "text", "text": json.dumps(proof)}, {"type": "image", "mimeType": "image/png", "data": base64.b64encode(content).decode()}]

    def verify_inspections(self, required):
        if not self.audit.exists() and not required:
            return
        records = private_image_bytes(self.audit, 4 * 1024 * 1024).splitlines()
        if not 1 <= len(records) <= self.maximum_inspections:
            raise ValueError("Gezielte eigene Bildprüfung fehlt oder überschreitet ihre Grenze")
        for line in records:
            proof = json.loads(line)
            arguments = proof["overview"] if "overview" in proof else {key: proof[key] for key in ["image", "box", "frame", "rotation", "scale"]}
            if "faint_text" in proof:
                arguments["faint_text"] = proof["faint_text"]
            if self.render(arguments)[1] != proof:
                raise ValueError("Bildprüfnachweis stimmt nicht mit den eigenen Originalpixeln überein")
