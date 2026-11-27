import hashlib
from copy import deepcopy
from io import BytesIO

from PIL import Image

from app.database import database
from app.models import WebsiteAsset, WebsiteBuild
from app.rebuild_prepared_visuals import prepared_visual_inputs
from app.source_media_overview import bitmap_overview, bitmap_overview_groups, original_bitmap_overview_input
from integration.fixtures import approved_customer
from integration.legacy_visual_metadata import original_bitmap_overviews, original_media_visual_metadata
from integration.support import IntegrationCase


class SourceMediaOverviewCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        approved_customer(1)
        self.build = database.session.query(WebsiteBuild).one()
        self.media, self.contents, self.assets = [], {}, []
        for index, size, color in [(0, (16, 32), "red"), (1, (32, 16), "blue")]:
            output = BytesIO()
            Image.new("RGB", size, color).save(output, format="PNG")
            content = output.getvalue()
            digest, path, url = hashlib.sha256(content).hexdigest(), f"assets/own-{index}.png", f"https://own.invalid/{index}.png"
            asset = WebsiteAsset(
                build_id=self.build.id,
                path=path,
                source_url=url,
                source_sha256=digest,
                sha256=digest,
                content_type="image/png",
                content=content,
            )
            database.session.add(asset)
            self.assets.append(asset)
            self.contents[path] = content
            self.media.append({"path": path, "url": url, "quality": "ORIGINAL_SIZE", "sha256": digest, "width": size[0], "height": size[1]})
        database.session.commit()
        self.metadata = original_bitmap_overviews(
            self.media,
            {path: len(content) for path, content in self.contents.items()},
            {entry["path"]: entry["sha256"] for entry in self.media},
            self.contents.__getitem__,
            0,
        )
        self.context = {"page_index": 0, "prepared_materials": {"media": self.media}}

    def test_native_own_assets_keep_exact_pixel_dimensions_colors_and_all_member_hashes(self):
        self.assertEqual(len(self.metadata), 1)
        content = original_bitmap_overview_input(self.build.id, self.metadata[0], self.context)
        self.assertEqual(hashlib.sha256(content).hexdigest(), self.metadata[0]["sha256"])
        self.assertEqual([member["path"] for member in self.metadata[0]["members"]], list(self.contents))
        with Image.open(BytesIO(content)) as image:
            self.assertEqual(image.getpixel((8, 32)), (255, 0, 0))
            self.assertEqual(image.getpixel((23, 63)), (255, 0, 0))
            self.assertEqual(image.getpixel((24, 32)), (255, 255, 255))
            self.assertEqual(image.getpixel((216, 32)), (0, 0, 255))
            self.assertEqual(image.getpixel((247, 47)), (0, 0, 255))
        self.assertEqual([asset.content for asset in self.assets], list(self.contents.values()))

    def test_native_plan_images_require_every_own_original_bitmap_and_reject_omitted_or_repeated_sheets(self):
        context = {**self.context, "prepared_visual_evidence": self.metadata}
        self.assertEqual(len(prepared_visual_inputs(self.build.id, context)), 1)
        for sheets in [[], [self.metadata[0], self.metadata[0]]]:
            with self.subTest(sheets=len(sheets)), self.assertRaises(ValueError):
                prepared_visual_inputs(self.build.id, {**context, "prepared_visual_evidence": sheets})
        partial = original_bitmap_overviews(
            self.media[:1],
            {path: len(content) for path, content in self.contents.items()},
            {entry["path"]: entry["sha256"] for entry in self.media},
            self.contents.__getitem__,
            0,
        )
        with self.assertRaisesRegex(ValueError, "lässt eigene"):
            prepared_visual_inputs(self.build.id, {**context, "prepared_visual_evidence": partial})

    def test_original_page_scope_includes_rendered_conditional_images_and_excludes_other_pages(self):
        pages = [{"url": f"https://own.invalid/{index}", "text": [], "links": [], "media": [], "interactive_elements": []} for index in range(2)]
        pages[0]["media"] = [{"url": self.media[0]["url"]}]
        item = {"id": "rendered-image", "kind": "RENDERED_MEDIA", "source": {"url": self.media[1]["url"], "alt": "Next", "width": 32, "height": 16}}
        item["origins"] = [{"collection": "rendered", "page": 1, "width": 1440, "position": 0, "field": "media", "state": "next"}]
        sheets = original_media_visual_metadata(
            {"source": {"pages": pages}},
            {"items": [item]},
            self.media,
            {path: len(content) for path, content in self.contents.items()},
            {entry["path"]: entry["sha256"] for entry in self.media},
            self.contents.__getitem__,
        )
        self.assertEqual(
            [(entry["page_index"], [member["path"] for member in entry["members"]]) for entry in sheets],
            [(0, [self.media[0]["path"]]), (1, [self.media[1]["path"]])],
        )

    def test_foreign_changed_missing_duplicate_or_false_sized_overview_members_are_rejected(self):
        for change in ["page", "hash", "missing", "duplicate", "size", "origin"]:
            entry = deepcopy(self.metadata[0])
            if change == "page":
                entry["page_index"] = 1
            elif change == "hash":
                entry["sha256"] = "0" * 64
            elif change == "missing":
                entry["members"].pop()
            elif change == "duplicate":
                entry["members"][1] = entry["members"][0]
            elif change == "size":
                entry["members"][0]["width"] += 1
            else:
                entry["members"][0]["source_sha256"] = "0" * 64
            with self.subTest(change=change), self.assertRaises(ValueError):
                original_bitmap_overview_input(self.build.id, entry, self.context)
        original = self.assets[0].source_sha256
        self.assets[0].source_sha256 = "0" * 64
        database.session.commit()
        with self.assertRaises(ValueError):
            original_bitmap_overview_input(self.build.id, self.metadata[0], self.context)
        self.assets[0].source_sha256 = original

    def test_oversized_and_animated_originals_need_separate_complete_evidence_instead_of_silent_resizing_or_first_frame_only(self):
        member = deepcopy(self.metadata[0]["members"][0])
        member["width"] = 4081
        with self.assertRaisesRegex(ValueError, "Bildaus"):
            bitmap_overview_groups([member])
        buffer = BytesIO()
        first, second = Image.new("RGB", (16, 32), "red"), Image.new("RGB", (16, 32), "blue")
        first.save(buffer, format="GIF", save_all=True, append_images=[second], duration=100, loop=0)
        content = buffer.getvalue()
        member.update(width=16, height=32, bytes=len(content), sha256=hashlib.sha256(content).hexdigest())
        with self.assertRaisesRegex(ValueError, "Animierte"):
            bitmap_overview([member], [content])
