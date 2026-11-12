import json
import os
from unittest.mock import patch

from app.database import database
from app.models import WebsiteBuild
from app.preview_publish import publish_checked_preview
from app.preview_release import prepare_checked_release, release_files
from app.website_publication import PublicationUnavailable, published_website
from integration.preview_release_fixtures import PreviewReleaseCase


class ActualPreviewReleaseCases(PreviewReleaseCase):
    def test_actual_artifact_inventory_rejects_unsafe_files_and_exact_size_and_count_overflow(self):
        root = self.directory / "own-artifact"
        root.mkdir()
        entry = root / "index.html"
        entry.write_bytes(b"x")
        entry.chmod(0o644)
        expected = release_files(root)
        for kind in ["empty", "writable", "symlink", "fifo"]:
            with self.subTest(unsafe_file=kind):
                if kind == "empty":
                    entry.write_bytes(b"")
                elif kind == "writable":
                    entry.chmod(0o666)
                elif kind == "symlink":
                    (root / "own-link").symlink_to(entry)
                else:
                    os.mkfifo(root / "own-link")
                with self.assertRaises(PublicationUnavailable):
                    release_files(root)
                (root / "own-link").unlink(missing_ok=True)
                entry.chmod(0o644)
                entry.write_bytes(b"x")
                self.assertEqual(release_files(root), expected)
        with (
            self.subTest(effective_owner_mismatch=True),
            patch("app.preview_release.os.geteuid", return_value=os.geteuid() + 1),
            self.assertRaises(PublicationUnavailable),
        ):
            release_files(root)
        large = root / "own-large.bin"
        for delta in [-1, 0, 1]:
            with self.subTest(total_size_offset=delta):
                with large.open("wb") as output:
                    output.truncate(256 * 1024 * 1024 - 1 + delta)
                large.chmod(0o644)
                if delta > 0:
                    with self.assertRaises(PublicationUnavailable):
                        release_files(root)
                else:
                    self.assertEqual(len(release_files(root)), 2)
        large.unlink()
        for index in range(9998):
            (root / f"own-{index}").touch(mode=0o600)
        for delta in [-1, 0, 1]:
            with self.subTest(file_count_offset=delta):
                if delta >= 0:
                    (root / f"own-last-{delta}").touch(mode=0o600)
                if delta > 0:
                    with self.assertRaises(PublicationUnavailable):
                        release_files(root)
                else:
                    self.assertEqual(len(release_files(root)), 10000 + delta)

    def test_real_git_artifact_identity_cached_bytes_and_required_checks_are_bound_before_publication(self):
        with self.repository(changed=False) as repository:
            commit = repository.git("rev-parse", "HEAD")
            with self.subTest(first_versioned_build=True):
                identity = prepare_checked_release(self.progress, repository, commit)
                self.assertEqual(identity["commit"], commit)
                self.assertEqual(identity["source_tree"], repository.git("rev-parse", commit + ":all_websites/" + repository.slug))
                self.assertEqual(self.progress.state["validated_release"], identity)
                self.assertEqual(self.progress.state["checks"]["selective_build"], "PASSED")
                self.assertEqual(database.session.get(WebsiteBuild, self.progress.build_id).review["validated_release"], identity)
            artifact = repository.root / "dist" / repository.slug
            with self.subTest(unchanged_cache_reused=True):
                self.assertEqual(prepare_checked_release(self.progress, repository, commit), identity)
            with self.subTest(cached_bytes_changed=True):
                (artifact / "index.html").write_bytes(b"Own changed bytes after validation")
                with self.assertRaisesRegex(PublicationUnavailable, "nach dem Build verändert"):
                    prepare_checked_release(self.progress, repository, commit)
            with self.subTest(invalid_commit=True), self.assertRaises(PublicationUnavailable):
                prepare_checked_release(self.progress, repository, "A" * 40)
            with self.subTest(required_check_missing=True):
                self.progress.save("VALIDATED", checks={**self.progress.state["checks"], "lint": "PENDING"})
                with self.assertRaisesRegex(PublicationUnavailable, "vorbereitenden Prüfungen"):
                    prepare_checked_release(self.progress, repository, commit)
            self.assertIsNone(published_website(repository.slug))

    def test_real_local_publication_confirms_exact_version_and_prevents_unchecked_or_changed_candidate(self):
        with self.repository(changed=False) as repository:
            commit = repository.git("rev-parse", "HEAD")
            with self.subTest(unchecked_candidate_never_published=True):
                with self.assertRaisesRegex(PublicationUnavailable, "Ungeprüfte Website"):
                    publish_checked_preview(self.progress, repository, commit)
                self.assertEqual(list(self.storage.iterdir()), [])
            identity = prepare_checked_release(self.progress, repository, commit)
            entry = self.storage / repository.slug / "current/index.html"
            with self.subTest(actual_local_publish_and_confirmation=True):
                publish_checked_preview(self.progress, repository, commit)
                published = published_website(repository.slug)
                for name in ["slug", "commit", "sequence", "source_tree"]:
                    self.assertEqual(published[name], identity[name])
                self.assertEqual(self.progress.state["stage"], "PREVIEW_PUBLISHED")
                self.assertGreaterEqual(self.progress.state["fast_publication"]["duration_seconds"], 0)
                self.assertEqual(entry.read_bytes(), (repository.site / "index.html").read_bytes())
            before = entry.read_bytes()
            with self.subTest(changed_candidate_preserves_current=True):
                (repository.root / "dist" / repository.slug / "index.html").write_bytes(b"Own invalid changed candidate")
                with self.assertRaises(PublicationUnavailable):
                    publish_checked_preview(self.progress, repository, commit)
                self.assertEqual(entry.read_bytes(), before)
                self.assertEqual(published_website(repository.slug), published)
            marker = self.storage / repository.slug / "current/.website-release.json"
            self.assertEqual(json.loads(marker.read_text())["commit"], commit)
