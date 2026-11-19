import hashlib
from io import BytesIO
from unittest.mock import patch

from PIL import Image, ImageDraw

from app.image_comparison import RestorationFidelityError
from app.source_media_preparation import prepare_source_media
from integration.media_cache_fixtures import MediaCacheCase


def marking_png(image):
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


class PortraitMarkingCase(MediaCacheCase):
    def setUp(self):
        super().setUp()
        boundary = patch("app.source_image_recovery.collect_public_media", new=self.transport)
        boundary.start()
        self.addCleanup(boundary.stop)
        image = Image.new("RGB", (167, 250), "white")
        ImageDraw.Draw(image).rectangle((40, 125, 60, 155), fill="blue")
        self.content = self.remote_content = marking_png(image)
        self.digest = hashlib.sha256(self.content).hexdigest()
        self.regions = {"regions": [{"source": [210, 480, 390, 660], "candidate": [210, 480, 390, 660], "reason": "Own unresolved marking"}]}
        root = self.directory / "authentication"
        path = root / "generated_images" / ("a" * 36) / ("exec-" + "b" * 36 + ".png")
        path.parent.mkdir(parents=True)
        path.write_bytes(marking_png(Image.new("RGB", (1024, 1536), "gray")))
        self.generated = {"image_path": str(path), "image_generated": True}
        self.application.config["CODEX_HOME"] = str(root)
        self.progress.state.pop("response")
        self.progress.save("SOURCE_READY", source={"pages": [{"media": [{"url": self.url, "kind": "img"}]}]}, media_plan=[])

    def read_marking(self, images, prompt, schema):
        if "regions" in schema["properties"]:
            self.assertEqual(images[0], self.content)
            return self.regions
        digest = next(iter(schema["properties"]["images"]["properties"]))
        return {"images": {digest: {"decision": "KEEP", "kind": "PORTRAIT"}}}

    def prepare_portrait(self):
        classification = {"images": {self.digest: {"decision": "RESTORE", "kind": "PORTRAIT"}}}
        with (
            patch("app.image_quality_cache.image_quality_call", return_value=classification),
            patch("app.image_restoration.image_quality_call", return_value=self.generated) as generation,
            patch("app.image_restoration.compare_restoration", side_effect=RestorationFidelityError("Own fabricated embroidery")),
            patch("app.restoration_markings.image_quality_call", side_effect=self.read_marking),
            patch("app.restoration_markings.compare_restoration", return_value=True) as final_review,
        ):
            prepare_source_media(self.progress, self.workspace)
        generation.assert_called_once()
        final_review.assert_called_once()
