import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PIL import Image

from app.assessment_document_bundle import AssessmentDocumentBundle
from app.assessment_image_catalogue import bind_image_catalogue
from app.source_image_server import SourceImageReader


def catalogue_image(index, padding=0):
    output = BytesIO()
    Image.new("RGB", (40, 30), (index % 256, index // 256, 100)).save(output, format="PNG")
    return output.getvalue() + b"\0" * padding


class DesignImageCatalogueCases(TestCase):
    def bundle(self, directory, sources):
        bundle = AssessmentDocumentBundle(Path(directory), {"request": "Design"}, inline=True)
        bind_image_catalogue(bundle, sources)
        return bundle, SourceImageReader(bundle.manifest_path)

    def test_collection_above_previous_total_and_individual_byte_limits_is_available_by_page(self):
        def sources():
            for index in range(17):
                yield catalogue_image(index, 8 * 1024 * 1024), {"url": f"https://own.invalid/{index}.png"}

        with TemporaryDirectory() as directory:
            bundle, reader = self.bundle(directory, sources)
            self.assertNotIn("images", bundle.manifest)
            self.assertEqual(bundle.manifest["image_catalogue"]["count"], 17)
            first = reader.catalogue.listing({})
            self.assertEqual(first["next_offset"], 16)
            last = reader.catalogue.listing({"offset": 16})
            self.assertEqual([entry["image"] for entry in last["images"]], [16])
            self.assertIsNone(last["next_offset"])
            self.assertGreater(last["images"][0]["bytes"], 8 * 1024 * 1024)
            result = reader.call("inspect_source_images", {"offset": 16})
            proof = json.loads(result[0]["text"])
            self.assertEqual(proof["images"][0]["width"], 40)
            self.assertEqual([entry["type"] for entry in result], ["text", "image"])
            reader.call("inspect_source_image", {"image": 16, "box": [0, 0, 40, 30]})
            reader.call("inspect_source_images", {})
            reader.verify_inspections(True)
            bundle.verify_delivery({"request": "Design"})

    def test_catalogue_has_no_previous_1024_image_limit_and_keeps_duplicate_origins(self):
        def sources():
            for index in range(1025):
                yield catalogue_image(index), {"page": index}
            yield catalogue_image(0), {"page": 9999}

        with TemporaryDirectory() as directory:
            _, reader = self.bundle(directory, sources)
            self.assertEqual(reader.catalogue.count, 1025)
            self.assertEqual(reader.catalogue.entry(0)["origins"], [{"page": 0}, {"page": 9999}])
            self.assertEqual(reader.catalogue.listing({"offset": 1024})["images"][0]["image"], 1024)

    def test_tampered_original_is_rejected_when_requested(self):
        with TemporaryDirectory() as directory:
            _, reader = self.bundle(directory, lambda: iter([(catalogue_image(0), {"page": 0})]))
            original = Path(directory) / reader.catalogue.entry(0)["path"]
            original.write_bytes(catalogue_image(1))
            with self.assertRaises(ValueError):
                reader.call("inspect_source_image", {"image": 0, "box": [0, 0, 4, 3]})

    def test_invalid_page_and_foreign_paths_are_rejected(self):
        with TemporaryDirectory() as directory:
            _, reader = self.bundle(directory, lambda: iter([(catalogue_image(0), {"page": 0})]))
            for arguments in ({"offset": -1}, {"limit": 17}, {"offset": 2}, {"offset": True}):
                with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                    reader.call("list_source_images", arguments)
            path = Path(directory) / "source-images/0.json"
            entry = json.loads(path.read_bytes())
            entry["path"] = "../foreign.png"
            path.write_text(json.dumps(entry))
            with self.assertRaises(ValueError):
                reader.catalogue.entry(0)
