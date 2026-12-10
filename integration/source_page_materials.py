import hashlib
from types import SimpleNamespace
from unittest.mock import patch

from app.build_artifact_files import json_artifact, write_artifact_file
from app.build_artifact_records import artifact_records, save_artifact_record
from app.database import database
from app.models import WebsiteBuild
from app.source_audit_execution import prepare_original_audit
from app.source_audit_storage import stored_original_audit
from app.source_function_inventory import inventory_digest
from app.source_page_capture import prepare_page_capture
from app.source_resource_preparation import prepare_source_resources
from app.test_cases.source_fixtures import source_page
from integration.generation_deletion_fixtures import GenerationDeletionCase


class SourcePageMaterialCases(GenerationDeletionCase):
    def test_page_resources_and_browser_evidence_merge_into_reusable_complete_site_inventory(self):
        self.exercise_merge(False)

    def test_dynamic_script_variants_merge_without_discarding_bytes_or_recapturing_page_evidence(self):
        self.exercise_merge(True)

    def exercise_merge(self, variants):
        for key in ("MOCK_BROWSER_REQUESTS", "MOCK_BROWSER_RESPONSES"):
            path = self.directory / key.lower()
            path.mkdir(mode=0o700)
            self.application.config[key] = str(path)
        build_id = self.base.id
        progress = SimpleNamespace(
            build_id=build_id,
            payload={},
            brief={"source_url": "https://own.example.invalid/", "slug": self.owner.slug},
            state={"pipeline": {"round": 1}},
            verify=lambda lock=False: None,
        )

        def save(stage, **values):
            progress.state.update(values, stage=stage)
            build = database.session.get(WebsiteBuild, build_id)
            build.review = progress.state
            database.session.commit()

        progress.save = save

        def collect(url, archive_directory, single_page):
            self.assertTrue(single_page)
            link = '<a href="/child">Unterseite</a>' if url.endswith("/") else ""
            script = '<script src="/logstate.php"></script>' if variants else ""
            content = f'<html lang="de"><title>Original</title><p>Inhalt {url}</p>{link}{script}</html>'.encode()
            digest = hashlib.sha256(content).hexdigest()
            page = {**source_page(content.decode(), url), "document_sha256": digest, "aliases": [url]}
            identity = {"url": url, "final_url": url, "sha256": digest}
            entry = {**identity, "key": inventory_digest(identity), "bytes": len(content), "content_type": "text/html"}
            write_artifact_file(archive_directory / (digest + ".body"), content)
            entries = [entry]
            if variants:
                body = f"window.ownState = {url!r};".encode()
                script_hash = hashlib.sha256(body).hexdigest()
                script_url = "https://own.example.invalid/logstate.php"
                page["scripts"] = [{"url": script_url, "text": body.decode()}]
                identity = {"url": script_url, "final_url": script_url, "sha256": script_hash}
                entries.append({**identity, "key": inventory_digest(identity), "bytes": len(body), "content_type": "application/javascript"})
                write_artifact_file(archive_directory / (script_hash + ".body"), body)
            manifest = {"version": 1, "bytes": sum(row["bytes"] for row in entries), "resources": entries}
            write_artifact_file(archive_directory / "index.json", json_artifact(manifest))
            return {"source_url": url, "pages": [page], "capture_pending": []}

        def browser(scoped):
            digest, proofs = inventory_digest(scoped.state["source"]), []
            capture = inventory_digest(scoped.state["source"]["source_url"])[:32]
            for width in (1440, 390):
                image = f"own-browser-fixture-{width}".encode()
                image_digest = hashlib.sha256(image).hexdigest()
                proof = {"audit_id": capture, "view": {"screenshot": {"sha256": image_digest}}}
                save_artifact_record(
                    "views", build_id, source_sha256=digest, page_index=0, width=width, proof=proof, screenshot=image, screenshot_sha256=image_digest
                )
                proofs.append(proof)
            summary = {"capture_id": capture, "evidence_sha256": inventory_digest(proofs), "interaction_complete": True}
            scoped.save("SOURCE_DOM_READY", original_audit={"pages": {"0": summary}, "source_sha256": digest})

        workspace = SimpleNamespace(root=self.initial, fingerprint=lambda: "own-baseline", inventory=lambda: [])
        with (
            patch("app.source_page_goal.collect_public_source", side_effect=collect),
            patch("app.source_page_goal.prepare_original_audit", side_effect=browser),
        ):
            prepare_page_capture(progress, workspace, SimpleNamespace(independent=True))
        state = progress.state
        self.assertTrue(state["source_page_capture_complete"])
        self.assertEqual(len(state["source"]["pages"]), 2)
        self.assertEqual(state["source"]["capture_pending"], [])
        self.assertTrue(state["original_resources"]["coverage_complete"])
        digest = inventory_digest(state["source"])
        self.assertEqual(state["original_snapshot"]["source_sha256"], digest)
        self.assertEqual(len(artifact_records("resources", build_id, source_sha256=digest)), 4 if variants else 2)
        if variants:
            response = state["original_resources"]["responses"]["https://own.example.invalid/logstate.php"]
            self.assertTrue(response["representative_only"])
            self.assertEqual(len(response["variants"]), 2)
        for index, summary in state["original_audit"]["pages"].items():
            stored_original_audit(build_id, digest, int(index), summary)
        with patch("app.source_resource_preparation.collect_public_resources") as fetch:
            prepare_source_resources(progress, self.initial)
            fetch.assert_not_called()
        with patch("app.source_audit_page.publish_browser_request") as publish:
            prepare_original_audit(progress)
            publish.assert_not_called()
