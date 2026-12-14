import hashlib
from io import BytesIO
from unittest.mock import patch

from reportlab.pdfgen.canvas import Canvas

from app.agent_workspace import AgentWorkspace
from app.build_artifact_records import persist_artifact_record, required_artifact
from app.build_progress import BuildProgress
from app.database import database
from app.media_process import MediaHttpUnavailable, MediaUnavailable
from app.models import WebsiteAsset, WebsiteBuild
from app.original_download_archive import captured_download, original_download_materials
from app.source_downloads import prepare_source_downloads
from app.source_function_inventory import inventory_digest
from app.source_original_downloads import prepare_original_downloads
from app.test_cases.source_fixtures import source_page
from app.website_capture_findings import capture_findings
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class OriginalDownloadCaptureCases(IntegrationCase):
    def test_unavailable_pdfs_are_documented_and_skipped_in_implementation(self):
        customer = approved_customer(1)
        build = database.session.query(WebsiteBuild).one()
        build.review, build.commit_sha = None, None
        database.session.commit()
        progress = BuildProgress({"build_id": build.id})
        urls = ["https://example.org/missing.pdf", "https://example.org/unreadable.pdf"]
        source = {"pages": [source_page("".join(f'<a href="{url}">Original PDF</a>' for url in urls), "https://own.invalid/")]}
        progress.save("SOURCE_READY", source=source, source_intent_policy=1)
        with (
            patch(
                "app.source_original_downloads.archived_source_download",
                side_effect=[MediaHttpUnavailable(404), ValueError("Original-PDF ist leer oder verschlüsselt")],
            ),
            patch("app.source_downloads.collect_source_download") as network,
        ):
            self.assertEqual(prepare_original_downloads(progress), {})
            network.assert_not_called()
        failures = progress.state["original_download_information"]["unavailable"]
        self.assertEqual(set(failures), set(urls))
        self.assertEqual({value["status"] for value in failures.values()}, {"UNAVAILABLE"})
        self.assertEqual({value["status"] for value in capture_findings(progress.state)}, {"DOCUMENTED"})
        self.assertEqual({value["url"] for value in original_download_materials(progress)}, set(urls))
        restarted = BuildProgress({"build_id": build.id})
        workspace = AgentWorkspace(self.directory / "implementation", customer.slug)
        with patch("app.source_downloads.collect_source_download") as network:
            self.assertEqual(prepare_source_downloads(restarted, workspace), [])
            network.assert_not_called()
        self.assertEqual(database.session.query(WebsiteAsset).count(), 0)

    def test_original_pdf_is_captured_before_planning_and_reused_for_implementation_without_network(self):
        customer = approved_customer(1)
        build = database.session.query(WebsiteBuild).one()
        build.review, build.commit_sha = None, None
        database.session.commit()
        progress = BuildProgress({"build_id": build.id})
        url = "https://example.org/own-original.pdf"
        source = {"pages": [source_page(f'<a href="{url}">Own original PDF</a>', "https://example.org/")]}
        output = BytesIO()
        canvas = Canvas(output)
        canvas.drawString(40, 700, "Own original PDF")
        canvas.save()
        content = output.getvalue()
        sha256 = hashlib.sha256(content).hexdigest()
        path = "assets/download-" + hashlib.sha256(url.encode()).hexdigest()[:20] + ".pdf"
        metadata = {
            "extension": ".pdf",
            "content_type": "application/pdf",
            "source_sha256": sha256,
            "sha256": sha256,
            "final_url": url,
            "filename": "own-original.pdf",
        }
        record = {**metadata, "kind": "FILE", "url": url, "path": path, "bytes": len(content)}
        asset = WebsiteAsset(
            build_id=build.id, path=path, source_url=url, content_type="application/pdf", source_sha256=sha256, sha256=sha256, content=content
        )
        database.session.add(asset)
        progress.save(
            "SOURCE_READY",
            source=source,
            source_downloads_policy=2,
            source_downloads_source_sha256=inventory_digest(source),
            source_downloads=[record],
        )
        with patch("app.source_downloads.collect_source_download") as network:
            prepare_original_downloads(progress)
            network.assert_not_called()
        self.assertEqual(captured_download(progress, url), (metadata, content))
        self.assertEqual(original_download_materials(progress)[0]["metadata"], metadata)
        self.assertFalse((self.directory / "implementation").exists())
        asset.content = None
        database.session.commit()
        workspace = AgentWorkspace(self.directory / "implementation", customer.slug)
        with patch("app.source_downloads.collect_source_download") as network:
            prepare_source_downloads(progress, workspace)
            network.assert_not_called()
        self.assertEqual((workspace.site / path).read_bytes(), content)
        original = required_artifact("resources", build.id)
        original.content = b"changed original PDF"
        persist_artifact_record(original)
        database.session.commit()
        with self.assertRaises(MediaUnavailable):
            captured_download(progress, url)
