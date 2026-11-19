import json
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from app.media_document import MediaDocument
from app.media_missing_image import missing_image_body, missing_image_response, valid_missing_image_response
from app.media_process import MediaImageUnavailable, MediaUnavailable, collect_public_media
from app.source_function_inventory import inventory_digest
from app.source_generation_hints import generation_text_hints
from app.source_media_scope import source_media_scope
from app.source_missing_images import missing_image_urls


class MissingSourceImageCases(TestCase):
    url = "https://own.example.invalid/nextshopcms/cmsimage.asp?id=123&fkt=2"
    image = '<img src="cmsimage.asp?id=123&amp;fkt=2" alt="" data-nxs-id="123" data-nxs-s="2">'

    def media(self, content):
        parser = MediaDocument(self.url)
        parser.feed(content)
        parser.close()
        return parser.media()

    def state(self):
        source = {"pages": [{"url": self.url, "text": ["Original information"], "media": self.media(self.image)}]}
        response = missing_image_response(self.url, "text/html; charset=UTF-8", missing_image_body)
        return {"source": source, "source_image_unavailable": {self.url: {**response, "source_sha256": inventory_digest(source)}}}

    def test_empty_original_image_contract_rejects_labels_handlers_sources_interactive_ancestors_and_ambiguous_references(self):
        self.assertTrue(self.media(self.image)[0]["empty_failed_fallback"])
        for content in [
            self.image.replace('alt=""', 'alt="Original information"'),
            self.image.replace('alt=""', 'alt="" title="Information"'),
            self.image.replace('alt=""', 'alt="" onerror="fallback()"'),
            self.image.replace('alt=""', 'alt="" srcset="other.png 2x"'),
            self.image.replace('alt=""', 'alt="" class="gallery"'),
            "<a href='/original'>" + self.image + "</a>",
            "<picture>" + self.image + "</picture>",
            "<div role='button'>" + self.image + "</div>",
            self.image + "<a href='/original'>" + self.image + "</a>",
            self.image.replace("fkt=2", "fkt=3"),
        ]:
            with self.subTest(content=content):
                self.assertNotIn("empty_failed_fallback", self.media(content)[0])

    def test_only_exact_bounded_original_cms_missing_image_response_has_a_distinct_transport_failure(self):
        response = missing_image_response(self.url, "text/html", missing_image_body)
        self.assertTrue(valid_missing_image_response(response))
        process = SimpleNamespace(returncode=2, communicate=Mock(return_value=(json.dumps(response).encode(), None)))
        with patch("app.media_process.subprocess.Popen", return_value=process), self.assertRaises(MediaImageUnavailable) as raised:
            collect_public_media(self.url)
        self.assertEqual(raised.exception.response, response)
        self.assertIsNone(missing_image_response(self.url, "image/png", missing_image_body))
        self.assertIsNone(missing_image_response(self.url, "text/html", missing_image_body + b"other"))
        self.assertIsNone(missing_image_response(self.url.replace("cmsimage.asp", "document.pdf"), "text/html", missing_image_body))
        for field, value in [("bytes", True), ("sha256", "a" * 64), ("final_url", "https://own.example.invalid/file"), ("extra", 1)]:
            with self.subTest(field=field):
                changed = {**response, field: value}
                self.assertFalse(valid_missing_image_response(changed))
                process.communicate.return_value = (json.dumps(changed).encode(), None)
                with patch("app.media_process.subprocess.Popen", return_value=process), self.assertRaises(MediaUnavailable):
                    collect_public_media(self.url)

    def test_missing_image_scope_keeps_original_information_failure_evidence_and_exact_source_binding(self):
        state = self.state()
        original = deepcopy(state)
        self.assertEqual(missing_image_urls(state), {self.url})
        page = state["source"]["pages"][0]
        self.assertEqual(source_media_scope(state, page), [])
        hint = generation_text_hints(state, page, 0)
        self.assertEqual((hint["text"], hint["media"]), (page["text"], []))
        self.assertEqual(hint["unavailable_media"][0]["final_url"], self.url)
        self.assertEqual(state, original)
        for change in ["alt", "contract", "source", "hash", "unknown"]:
            candidate = deepcopy(state)
            if change == "alt":
                candidate["source"]["pages"][0]["media"][0]["alt"] = "Original information"
            elif change == "contract":
                candidate["source"]["pages"][0]["media"][0].pop("empty_failed_fallback")
            elif change == "source":
                candidate["source"]["pages"][0]["text"].append("Changed original")
            elif change == "hash":
                candidate["source_image_unavailable"][self.url]["sha256"] = "a" * 64
            else:
                candidate["source_image_unavailable"][self.url]["unknown"] = True
            with self.subTest(change=change), self.assertRaises(MediaUnavailable):
                missing_image_urls(candidate)
