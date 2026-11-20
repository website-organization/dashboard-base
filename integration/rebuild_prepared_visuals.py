import hashlib
from copy import deepcopy
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.database import database
from app.job_deferred import JobDeferred
from app.models import WebsiteAsset, WebsiteBuild
from app.rebuild_panorama_visuals import panorama_visual_metadata
from app.rebuild_plan_visuals import rebuild_visual_inputs, rebuild_visual_metadata, validate_rebuild_visual_arguments
from app.rebuild_prepared_visuals import prepared_visual_metadata
from app.source_audit_execution import prepare_original_audit
from app.source_function_inventory import inventory_digest
from integration.fixtures import approved_customer
from integration.source_audit_fixture import original_audit_fixture, original_audit_proof, publish_original_audit_proof
from integration.support import IntegrationCase


class RebuildPreparedVisualCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        capture = patch("app.source_capture_archive.capture", None)
        capture.start()
        self.addCleanup(capture.stop)
        self.build, self.progress, _, responses = original_audit_fixture(self)
        with self.assertRaises(JobDeferred):
            prepare_original_audit(self.progress)
        publish_original_audit_proof(self.progress, responses, original_audit_proof(self.progress, responses))
        prepare_original_audit(self.progress)
        output = BytesIO()
        Image.new("RGB", (160, 192), "red").save(output, format="PNG")
        self.content = output.getvalue()
        self.asset = WebsiteAsset(
            build_id=self.build.id,
            path="assets/original-prepared-sharp.png",
            source_url=self.progress.state["source"]["source_url"] + "portrait.jpg",
            source_sha256="b" * 64,
            sha256=hashlib.sha256(self.content).hexdigest(),
            content_type="image/png",
            content=self.content,
        )
        database.session.add(self.asset)
        database.session.commit()
        self.entry = {
            "path": self.asset.path,
            "url": self.asset.source_url,
            "quality": "RESTORE",
            "sha256": self.asset.sha256,
            "width": 160,
            "height": 192,
        }
        self.context = {
            "page_index": 0,
            "source_sha256": inventory_digest(self.progress.state["source"]),
            "visual_evidence": rebuild_visual_metadata(self.progress.state, self.build.id)["0"],
            "prepared_visual_evidence": self.metadata(),
        }

    def metadata(self):
        return prepared_visual_metadata([self.entry], {self.asset.path: len(self.content)}, {self.asset.path: self.asset.source_sha256})

    def test_actual_prepared_pixels_follow_original_views_and_changed_or_reordered_attachments_are_rejected(self):
        images = rebuild_visual_inputs(self.build.id, self.context)
        self.assertEqual(len(images), 3)
        self.assertEqual(images[-1], self.content)
        validate_rebuild_visual_arguments(self.context, images)
        for wrong in [images[:2], list(reversed(images)), [*images[:2], b"different pixels"]]:
            with self.subTest(length=len(wrong)), self.assertRaisesRegex(ValueError, "Originalbild"):
                validate_rebuild_visual_arguments(self.context, wrong)
        native = {**self.entry, "path": "assets/contact.png", "quality": "TEXT_GRAPHIC"}
        self.assertEqual(prepared_visual_metadata([native], {}, {}), [])
        foreign_context = deepcopy(self.context)
        foreign_context["page_index"] = None
        with self.assertRaisesRegex(ValueError, "Globale"):
            rebuild_visual_inputs(self.build.id, foreign_context)

    def test_foreign_changed_or_falsely_sized_prepared_assets_cannot_supply_visual_evidence(self):
        foreign = approved_customer(2)
        self.assertNotEqual(self.build.customer_id, foreign.id)
        self.asset.build_id = database.session.query(WebsiteBuild).filter_by(customer_id=foreign.id).one().id
        database.session.commit()
        with self.assertRaisesRegex(ValueError, "Eigene"):
            rebuild_visual_inputs(self.build.id, self.context)
        self.asset.build_id = self.build.id
        database.session.commit()
        for field, value, message in [("content", b"changed", "Größe"), ("source_sha256", "c" * 64, "Eigene")]:
            original = getattr(self.asset, field)
            setattr(self.asset, field, value)
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, message):
                rebuild_visual_inputs(self.build.id, self.context)
            setattr(self.asset, field, original)
        modified = deepcopy(self.context)
        modified["prepared_visual_evidence"][0]["width"] = 200
        with self.assertRaisesRegex(ValueError, "Abmessungen"):
            rebuild_visual_inputs(self.build.id, modified)

    def test_panorama_overview_contains_all_actual_own_faces_and_rejects_missing_foreign_or_changed_images(self):
        media, contents = [], {}
        for index, color in enumerate(["red", "green", "blue", "yellow", "purple", "orange"]):
            buffer = BytesIO()
            Image.new("RGB", (160, 160), color).save(buffer, format="PNG")
            content = buffer.getvalue()
            path, url = f"assets/face-{index}.png", self.asset.source_url + f"/{index}"
            digest = hashlib.sha256(content).hexdigest()
            database.session.add(
                WebsiteAsset(
                    build_id=self.build.id, path=path, source_url=url, source_sha256=digest, sha256=digest, content_type="image/png", content=content
                )
            )
            media.append({"path": path, "url": url, "quality": "ORIGINAL_PROJECTION", "sha256": digest, "width": 160, "height": 160})
            contents[path] = content
        database.session.commit()
        source = {"pages": [{"panoramas": [{"scenes": [{"faces": [entry["url"] for entry in media]}]}]}]}
        metadata = panorama_visual_metadata(
            media,
            source,
            {name: len(body) for name, body in contents.items()},
            {entry["path"]: entry["sha256"] for entry in media},
            contents.__getitem__,
        )
        context = {**self.context, "prepared_materials": {"media": media}, "prepared_visual_evidence": metadata}
        images = rebuild_visual_inputs(self.build.id, context)
        validate_rebuild_visual_arguments(context, images)
        self.assertEqual(len(images), 3)
        with Image.open(BytesIO(images[-1])) as image:
            self.assertEqual(image.size, (2304, 408))
            self.assertGreater(image.getpixel((192, 220))[0], 240)
            self.assertGreater(image.getpixel((960, 220))[2], 240)
        for change in ["missing", "changed", "foreign", "order", "page"]:
            modified = deepcopy(context)
            sheet = modified["prepared_visual_evidence"][0]
            if change == "missing":
                modified["prepared_visual_evidence"] = []
            elif change == "changed":
                sheet["sha256"] = "0" * 64
            elif change == "foreign":
                sheet["members"][0]["source_sha256"] = "0" * 64
            elif change == "order":
                sheet["members"].reverse()
            else:
                sheet["page_index"] = 1
            with self.subTest(change=change), self.assertRaises(ValueError):
                rebuild_visual_inputs(self.build.id, modified)
