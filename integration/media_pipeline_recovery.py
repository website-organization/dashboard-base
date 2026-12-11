import base64
import hashlib
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from PIL import Image

from app.admin_media_access import AdminMediaAccess
from app.download_formats import verified_download
from app.function_download_filename import binary_download_filename
from app.source_image_urls import source_image_urls
from app.website_initial_media_task import initial_media_task
from app.website_media_binding import bind_media_results
from app.website_media_orders import mapping_media_orders, media_tasks, require_media_bindings
from app.website_media_sources import image_family
from app.website_planning_validation import validate_mapping


class MediaPipelineRecoveryCases(TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.site = Path(self.temporary.name)
        (self.site / "assets").mkdir()

    def image(self, name, size=(400, 300), color="blue"):
        content = BytesIO()
        Image.new("RGB", size, color).save(content, format="PNG")
        path = "assets/" + name
        (self.site / path).write_bytes(content.getvalue())
        return {
            "path": path,
            "url": "https://own.invalid/" + name,
            "width": size[0],
            "height": size[1],
            "sha256": hashlib.sha256(content.getvalue()).hexdigest(),
        }

    def order(self, image, identifier=None):
        return {
            "original_reference": identifier or image["url"],
            "source_urls": [image["url"]],
            "action": "ENHANCE",
            "instruction": "Original einmal verbessern",
            "expected_result": "Schärfer",
            "placements": [],
            "treatment": "IMPROVE",
        }

    def test_limit_missing_original_and_favicon_preserve_all_mapping_references(self):
        library = [self.image(f"{index}.png", color=(index * 15, 0, 0)) for index in range(14)]
        orders = [self.order(image, f"position-{index}-{copy}") for index, image in enumerate(library) for copy in range(4)]
        orders += mapping_media_orders({}, {"items": []}, [], {"favicon": "Own favicon"})
        orders.append(self.order({"url": "https://own.invalid/missing.png"}))
        tasks = media_tasks(orders, library, self.site)
        self.assertEqual(len([task for task in tasks if not task.get("skip_reason")]), 11)
        self.assertEqual(len([task for task in tasks if task.get("skip_reason")]), 5)
        records = {task["id"]: {"status": "SKIPPED", "error": task.get("skip_reason") or "Einmaliger Versuch fehlgeschlagen"} for task in tasks}
        workspace = SimpleNamespace(site=self.site)
        retained, bindings = bind_media_results(tasks, records, workspace, library)
        require_media_bindings(orders, bindings)
        self.assertEqual(len(retained), 14)
        self.assertEqual(sum(binding["status"] == "ORIGINAL" for binding in bindings), 14)
        self.assertEqual(sum(binding["status"] == "UNAVAILABLE" for binding in bindings), 2)

    def test_thumbnail_uses_one_master_and_is_derived_from_approved_bytes(self):
        master, thumbnail = self.image("03.png"), self.image("tn03.png", (110, 85), "red")
        tasks = media_tasks([self.order(master), self.order(thumbnail)], [master, thumbnail], self.site)
        self.assertEqual(len(tasks), 1)
        task = tasks[0]
        self.assertEqual(task["original"]["path"], master["path"])
        access = AdminMediaAccess(
            self.site / "medium", self.site / master["path"], lambda **values: None, [], {"format": "PNG", "aspect_ratio": "4:3"}
        )
        original = (self.site / thumbnail["path"]).read_bytes()
        result = BytesIO()
        Image.new("RGB", (800, 600), "green").save(result, format="PNG")
        access.generated({"status": "completed", "result": base64.b64encode(result.getvalue()).decode()})
        access.call("select_medium", {"variant": "1"})
        workspace = SimpleNamespace(
            site=self.site, receive_media=lambda files: [(self.site / name).write_bytes(body) for name, body in files.items()]
        )
        _, bindings = bind_media_results(tasks, {task["id"]: {"status": "COMPLETED", "approved": access.approved}}, workspace, [master, thumbnail])
        own = next(binding for binding in bindings if binding["original_path"] == thumbnail["path"])
        with Image.open(self.site / own["approved_path"]) as image:
            self.assertEqual(image.size, (110, 85))
            self.assertEqual(image.convert("RGB").getpixel((0, 0)), (0, 128, 0))
        self.assertEqual((self.site / thumbnail["path"]).read_bytes(), original)

    def test_design_order_survives_null_mapping_and_css_queries_remain_distinct(self):
        image = self.image("background.png")
        source = {
            "pages": [
                {
                    "media": [{"url": image["url"], "kind": "css"}, {"url": "https://own.invalid/index.php?resize=photo", "kind": "img"}],
                    "links": [{"url": "https://own.invalid/index.php?article=2"}],
                }
            ]
        }
        self.assertEqual(set(source_image_urls(source)), {image["url"], "https://own.invalid/index.php?resize=photo"})
        element = {"id": "own", "media_work": None, "execution_target": "IMPLEMENTATION", "placements": [], "treatment": "IMPROVE"}
        element["placements"] = [
            {"page_id": "start", "location": str(index), "improvement": instruction}
            for index, instruction in enumerate((None, "", "  ", "Vorhandene konkrete Anweisung"))
        ]
        catalogue = {"items": [{"id": "own", "kind": "MEDIA", "source": {"url": image["url"]}}]}
        design = {
            "image_positions": [{"source_reference": image["url"], "treatment": "IMPROVE", "instruction": "KI-Schärfung", "page_ids": ["start"]}]
        }
        orders = mapping_media_orders(source, catalogue, [element], design)
        element["original_finding_resolution"] = None
        validate_mapping({"elements": [element]}, catalogue["items"])
        self.assertTrue(orders)
        self.assertEqual(element["execution_target"], "MEDIA_PREPARATION")
        self.assertEqual([place["improvement"] for place in element["placements"]], ["KI-Schärfung"] * 3 + ["Vorhandene konkrete Anweisung"])
        self.assertEqual(len(media_tasks(orders, [image], self.site)), 1)

    def test_feed_download_preserves_bytes_and_gets_a_usable_filename(self):
        content = b'<?xml version="1.0"?><rss version="2.0"><channel><title>Own</title></channel></rss>'
        url = "https://own.invalid/comments/feed/"
        extension, kind, body = verified_download("application/octet-stream", content, url)
        self.assertEqual((extension, kind, body), (".xml", "application/rss+xml", content))
        record = {"filename": None, "final_url": url, "extension": extension}
        self.assertEqual(binary_download_filename(record, {}, "https://own.invalid/"), "feed.xml")
        record["final_url"] = "https://own.invalid/index.php?feed=rss"
        self.assertEqual(binary_download_filename(record, {}, "https://own.invalid/"), "index.xml")

    def test_design_crop_determines_the_output_ratio(self):
        image = self.image("banner.png")
        order = {**self.order(image), "instruction": "Fotoausschnitt box=[20,10,200,100] verbessern"}
        task = media_tasks([order], [image], self.site)[0]
        planned = initial_media_task(task, self.site / image["path"], self.site)
        self.assertEqual(planned["aspect_ratio"], "2:1")

    def test_known_cms_thumbnail_sizes_share_a_master_without_merging_different_images(self):
        first = "https://own.invalid/.cm4all/uproc.php/0/photo.jpg/picture-"
        self.assertEqual(image_family(first + "200"), image_family(first + "1600"))
        self.assertEqual(image_family("https://own.invalid/cmsimage.asp?id=5&size=1"), image_family("https://own.invalid/cmsimage.asp?id=5&size=3"))
        self.assertNotEqual(image_family("https://own.invalid/cmsimage.asp?id=5"), image_family("https://own.invalid/cmsimage.asp?id=6"))
