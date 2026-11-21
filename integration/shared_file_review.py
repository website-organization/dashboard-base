import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from app.assessment_document_bundle import AssessmentDocumentBundle, document_json
from app.assessment_documents import prepare_assessment_documents
from app.assessment_images import MissingImageInspection, verify_assessment_images
from app.shared_file_materials import build_file_reviews
from app.shared_file_prompt import reviewed_file_prompt
from app.shared_file_review import shared_file_identity, verify_file_coverage
from app.source_document_server import SourceDocumentReader
from app.source_image_server import SourceImageReader


class SharedFileReviewCases(TestCase):
    def setUp(self):
        self.url = "https://original.example.invalid/site.css"
        self.text = "p{color:red}"
        self.file = {"url": self.url, "final_url": self.url, "text": self.text, "sha256": "a" * 64, "content_type": "text/css", "pages": [0, 1]}
        self.group = {"ranges": [{"first": 0, "last": 0}], "effects": "Rote Absätze", "page_checks": "Lesbarkeit der konkreten Absätze prüfen"}
        self.state = {"stage": "REBUILD_PLANNING", "source": {"pages": []}}

    def verify(self):
        pass

    def save(self, stage, **changes):
        self.assertEqual(stage, self.state["stage"])
        self.state.update(changes)

    def assess(self, file):
        return {
            "identity": shared_file_identity(file),
            "analysis": {"groups": [self.group]},
            "rules": 1,
            "review": {"complete": True, "findings": []},
        }

    def run_scope(self, file, page):
        context = {"prepared_materials": {"original_resource_texts": [file]}, "page_index": page, "page_content": f"Originalseite {page}"}
        with build_file_reviews(self):
            return reviewed_file_prompt(context, context)

    def test_exact_file_review_survives_restart_each_page_keeps_its_content_and_changed_bytes_require_another_review(self):
        with patch("app.shared_file_materials.assess_shared_file", side_effect=self.assess) as assess:
            first, documents = self.run_scope(self.file, 0)
            second, same = self.run_scope(self.file, 1)
            self.assertEqual(assess.call_count, 1)
            self.assertEqual(documents, same)
            self.assertNotEqual(first["page_content"], second["page_content"])
            self.assertEqual(first["shared_file_reviews"], second["shared_file_reviews"])
            self.assertEqual(first["prepared_materials"]["original_resource_texts"][0]["text"], {"reviewed_file": shared_file_identity(self.file)})
            self.run_scope({**self.file, "sha256": "b" * 64}, 1)
            self.assertEqual(assess.call_count, 2)
            self.run_scope({**self.file, "final_url": self.url + "?v=2"}, 1)
            self.assertEqual(assess.call_count, 3)

    def test_first_page_receives_remaining_originals_and_next_page_reuses_the_completed_review(self):
        other = {**self.file, "url": "second.css", "final_url": "second.css", "text": "p{color:blue}", "sha256": "b" * 64}
        context = {"prepared_materials": {"original_resource_texts": [self.file, other]}, "page_index": 0}
        with build_file_reviews(self), patch("app.shared_file_materials.assess_shared_file", side_effect=self.assess) as assess:
            for _ in range(2):
                prompt, docs = reviewed_file_prompt(context, context)
                self.assertEqual(assess.call_count, 1)
                self.assertEqual(len(docs), 1)
                self.assertEqual(prompt["prepared_materials"]["original_resource_texts"][1]["text"], other["text"])
            _, docs = reviewed_file_prompt({**context, "page_index": 1}, context)
            self.assertEqual(assess.call_count, 2)
            self.assertEqual(len(docs), 2)

    def test_no_reuse_of_incomplete_analysis_and_original_remains_required(self):
        record = {**self.assess(self.file), "review": {"complete": False, "findings": ["Originalwirkung offen"]}}
        with patch("app.shared_file_materials.assess_shared_file", return_value=record) as assess:
            for i in (0, 1):
                prompt, docs = self.run_scope(self.file, i)
                self.assertEqual(docs, {})
                self.assertEqual(prompt["prepared_materials"]["original_resource_texts"][0]["text"], self.text)
            self.assertEqual(assess.call_count, 1)
        with self.assertRaisesRegex(ValueError, "nicht alle"):
            verify_file_coverage({"groups": [self.group]}, 2)
        with self.assertRaisesRegex(ValueError, "mehrfach"):
            verify_file_coverage({"groups": [self.group, self.group]}, 1)

    def test_optional_original_is_available_and_does_not_replace_mandatory_page_evidence(self):
        with TemporaryDirectory() as directory:
            prompt = {"original": "konkrete Seiteninhalte"}
            bundle = AssessmentDocumentBundle(Path(directory), prompt)
            key = hashlib.sha256(document_json({"literal": self.text})).hexdigest()
            bundle.bind_optional({key: self.text})
            reader = SourceDocumentReader(bundle.manifest_path)

            def query(ident):
                return reader.read({"requests": [{"id": ident, "offset": 0, "limit": 4096}]})[0]["content"]

            self.assertEqual(json.loads(query(key)), {"literal": self.text})
            with self.assertRaisesRegex(ValueError, "nicht vollständig"):
                bundle.verify_delivery(prompt)
            query(bundle.node["document"])
            bundle.verify_delivery(prompt)
            (bundle.directory / (key + ".json")).write_text("changed")
            with self.assertRaises(ValueError):
                bundle.verify_delivery(prompt)

    def test_short_page_with_reviewed_files_stays_inline_and_large_or_forced_inputs_require_all_external_documents(self):
        key = hashlib.sha256(document_json({"literal": self.text})).hexdigest()
        cases = [(65536, False, False, True), (1048500, False, False, False), (32, True, False, False), (8, False, True, False)]
        for size, inspect, force, direct in cases:
            prompt = {"instructions": "Prüfen", "content": "x" * size, "required_image_inspection": inspect}
            with self.subTest(size=size, inspect=inspect, force=force), TemporaryDirectory() as root:
                wire, _, bundle = prepare_assessment_documents(
                    Path(root), prompt, ["codex", "exec"], optional_documents={key: self.text}, allow_inline=not force
                )
                self.assertLessEqual(len(wire), 1048576)
                self.assertEqual(bundle.inline, direct)
                reader = SourceDocumentReader(bundle.manifest_path)
                self.assertEqual(json.loads(reader.read({"requests": [{"id": key}]})[0]["content"]), {"literal": self.text})
                if direct:
                    self.assertEqual(json.loads(wire)["request"], prompt)
                    self.assertEqual(reader.read({"requests": []}), [])
                    bundle.verify_delivery(prompt)
                    with self.assertRaisesRegex(ValueError, "verändert"):
                        bundle.verify_delivery({**prompt, "content": "vertauscht"})
                else:
                    with self.assertRaisesRegex(ValueError, "nicht vollständig"):
                        bundle.verify_delivery(prompt)

    def test_inline_review_keeps_mandatory_image_inspection_bound_to_original_pixels(self):
        prompt = {"required_image_inspection": True}
        key = hashlib.sha256(document_json({"literal": self.text})).hexdigest()
        for documents in (None, {key: self.text}):
            with self.subTest(shared=bool(documents)), TemporaryDirectory() as temp:
                root = Path(temp)
                image = root / "original-0.png"
                Image.new("RGB", (4, 4), "red").save(image)
                image.chmod(0o600)
                wire, _, bundle = prepare_assessment_documents(
                    root, prompt, ["codex", "exec"], [image], optional_documents=documents, allow_inline=True
                )
                self.assertTrue(bundle.inline)
                self.assertEqual(SourceDocumentReader(bundle.manifest_path).read({"requests": []}), [])
                self.assertEqual(json.loads(wire)["images"], bundle.manifest["images"])
                bundle.verify_delivery(prompt)
                with self.assertRaises(MissingImageInspection):
                    verify_assessment_images(bundle, True)
                SourceImageReader(bundle.manifest_path).inspect({"image": 0, "box": [0, 0, 3, 2]})
                verify_assessment_images(bundle, True)
