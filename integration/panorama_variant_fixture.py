import hashlib
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.database import database
from app.models import WebsiteImageQuality
from app.panorama_quality_readings import panorama_quality_policy
from app.panorama_reference_cache import preserve_original_panorama
from app.panorama_variant_candidates import panorama_scene_groups
from app.panorama_variant_identity import panorama_variant_identity
from app.panorama_variant_protocol import variant_flags
from app.source_function_inventory import inventory_digest
from app.source_panorama_media import prepare_panorama_media
from integration.media_cache_fixtures import MediaCacheCase


class AuthenticPanoramaCase(MediaCacheCase):
    def prepare_variant(self):
        scenes, library = [], {}
        for name, size, decision in [("source", 100, "RESTORE"), ("candidate", 200, "KEEP")]:
            urls = []
            for index in range(6):
                stream = BytesIO()
                Image.new("RGB", (size, size), (20 + index * 20, 80, 160)).save(stream, format="PNG")
                content = stream.getvalue()
                digest = hashlib.sha256(content).hexdigest()
                url = f"https://own.example.invalid/{name}-{index}.png"
                urls.append(url)
                library[url] = {"source_sha256": digest}
                preserve_original_panorama(self.progress, self.customer.id, {"source_sha256": digest}, content, size)
                readings = [{"decision": decision, "kind": "PHOTO"} for _ in range(2)]
                value = {"version": 1, "size": [size, size], "readings": readings}
                database.session.add(
                    WebsiteImageQuality(
                        customer_id=self.customer.id,
                        source_sha256=digest,
                        policy=panorama_quality_policy,
                        assessment=value,
                        sha256=inventory_digest(value),
                    )
                )
                database.session.commit()
            scenes.append({"url": f"https://own.example.invalid/{name}", "faces": urls, "face_size": size, "tile_scale": 1.25})
        self.source = {"pages": [{"panoramas": [{"scenes": scenes}]}]}
        self.progress.save("PANORAMA_QUALITY", source=self.source)
        groups = panorama_scene_groups(self.source)
        self.proposal = {"source": groups[0], "candidate": groups[1]}
        self.library = library
        self.identity, self.contents = panorama_variant_identity(self.customer.id, self.source, self.proposal, library)

    def read_variant(self, images, prompt, schema):
        self.assertLessEqual(len(images), 6)
        keys = schema["properties"]["faces"]["required"]
        item = {**dict.fromkeys(variant_flags, True), "uncertain": False, "observations": ["Own matching authentic capture"]}
        return {"faces": {key: dict(item) for key in keys}}

    def prepare_variant_media(self):
        def collect(url):
            content = self.contents[url]
            digest = hashlib.sha256(content).hexdigest()
            return {"source_sha256": digest, "sha256": digest, "content_type": "image/png", "extension": ".png"}, content

        with patch("app.source_panorama_media.collect_public_media", side_effect=collect):
            prepare_panorama_media(self.progress, self.workspace)
        self.library = {entry["url"]: entry for entry in self.progress.state["media_library"]}

    def keep_output(self, images, prompt, schema):
        return {"images": dict.fromkeys(schema["properties"]["images"]["required"], {"decision": "KEEP", "kind": "PHOTO"})}
