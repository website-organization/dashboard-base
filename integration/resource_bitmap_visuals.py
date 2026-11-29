import hashlib
from copy import deepcopy
from io import BytesIO

from PIL import Image

from app.build_artifact_records import artifact_records, persist_artifact_record
from app.database import database
from app.models import WebsiteBuild
from app.resource_bitmap_visuals import original_resource_visual_inputs, original_resource_visual_metadata
from app.source_function_inventory import inventory_digest
from app.source_resource_storage import store_original_resource
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class ResourceBitmapVisualCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        approved_customer(1)
        self.build = database.session.query(WebsiteBuild).one()
        self.source = {"source_url": "https://original.example/", "pages": [{"url": "https://original.example/"}]}
        self.digest = inventory_digest(self.source)
        self.items = []
        self.resources = []
        for index, animated in enumerate([False, True]):
            buffer = BytesIO()
            image = Image.new("RGBA", (24, 18), (255, 0, 0, 255))
            if animated:
                image.save(
                    buffer, format="GIF", save_all=True, append_images=[Image.new("RGBA", (24, 18), (0, 0, 255, 255))], duration=[100, 200], loop=0
                )
            else:
                image.save(buffer, format="PNG")
            content = buffer.getvalue()
            url = f"https://original.example/technical-{index}." + ("gif" if animated else "png")
            sha256 = hashlib.sha256(content).hexdigest()
            key = inventory_digest({"url": url, "final_url": url, "sha256": sha256})
            entry = {
                "key": key,
                "url": url,
                "final_url": url,
                "sha256": sha256,
                "bytes": len(content),
                "content_type": "image/gif" if animated else "image/png",
            }
            store_original_resource(self.build.id, self.digest, entry, content)
            self.resources.append(entry)
            origin = [{"page": 0, "collection": "source", "position": index}]
            self.items.extend(
                [
                    {"id": f"media-{index}", "kind": "MEDIA", "source": {"url": url, "kind": "css"}, "origins": origin},
                    {
                        "id": f"resource-{index}",
                        "kind": "RESOURCE",
                        "source": {"url": url, "response": {**entry, "status": "CAPTURED"}},
                        "origins": origin,
                    },
                ]
            )
        database.session.commit()
        self.context = {
            "page_index": 0,
            "source_sha256": self.digest,
            "groups": [{"kind": kind, "items": [item for item in self.items if item["kind"] == kind]} for kind in ["MEDIA", "RESOURCE"]],
            "prepared_materials": {"original_image_references": []},
        }
        self.metadata = original_resource_visual_metadata(self.build.id, {"source": self.source}, {"items": self.items}, [])
        self.context["prepared_visual_evidence"] = self.metadata

    def test_native_sql_includes_all_original_pixels_animation_frames_and_durations(self):
        images = original_resource_visual_inputs(self.build.id, self.context)
        self.assertEqual(len(images), 1)
        members = self.metadata[0]["members"]
        self.assertEqual(len(members), 3)
        animated = [member for member in members if member["frame_count"] == 2]
        self.assertEqual([member["frame"] for member in animated], [0, 1])
        self.assertEqual([member["duration_ms"] for member in animated], [100, 200])
        self.assertEqual(len({member["rgba_sha256"] for member in animated}), 2)
        self.assertEqual(hashlib.sha256(images[0]).hexdigest(), self.metadata[0]["sha256"])
        with Image.open(BytesIO(images[0])) as image:
            self.assertEqual(image.size, (self.metadata[0]["width"], self.metadata[0]["height"]))

    def test_missing_frames_entire_overview_or_forged_metadata_are_rejected(self):
        for change in ["frame", "overview", "source", "duration", "dimensions"]:
            context = deepcopy(self.context)
            if change == "overview":
                context["prepared_visual_evidence"] = []
            else:
                member = context["prepared_visual_evidence"][0]["members"][0]
                if change == "frame":
                    context["prepared_visual_evidence"][0]["members"].pop()
                elif change == "source":
                    member["resource_sha256"] = "0" * 64
                elif change == "duration":
                    member["duration_ms"] += 10
                else:
                    member["width"] += 1
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "Übersicht"):
                original_resource_visual_inputs(self.build.id, context)

    def test_foreign_build_and_changed_original_response_bytes_are_rejected(self):
        other = approved_customer(2)
        foreign = database.session.query(WebsiteBuild).filter_by(customer_id=other.id).one()
        with self.assertRaisesRegex(ValueError, "Quellbestand"):
            original_resource_visual_inputs(foreign.id, self.context)
        row = next(iter(artifact_records("resources", self.build.id)), None)
        content = row.content
        row.content = b"changed captured image"
        persist_artifact_record(row)
        with self.assertRaisesRegex(ValueError, "Antwortbytes"):
            original_resource_visual_inputs(self.build.id, self.context)
        row.content = content
        persist_artifact_record(row)

    def test_existing_media_are_not_duplicated_and_only_explicit_unavailable_responses_can_be_absent(self):
        media = [{"url": self.resources[0]["url"]}]
        metadata = original_resource_visual_metadata(self.build.id, {"source": self.source}, {"items": self.items}, media)
        context = {**self.context, "prepared_materials": {"original_image_references": media}, "prepared_visual_evidence": metadata}
        self.assertEqual(len(metadata[0]["members"]), 2)
        self.assertEqual(len(original_resource_visual_inputs(self.build.id, context)), 1)
        context = deepcopy(self.context)
        context["groups"][1]["items"].pop()
        with self.assertRaisesRegex(ValueError, "Antwortbeleg"):
            original_resource_visual_inputs(self.build.id, context)
