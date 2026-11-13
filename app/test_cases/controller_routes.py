import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from app.controller_test_source import controller_module
from app.test_cases.controller_values import domain_record


class ControllerRouteCases(unittest.TestCase):
    def setUp(self):
        self.preview = controller_module("preview_routes")
        self.status = controller_module("domain_status")
        self.files = controller_module("domain_files")
        self.error = controller_module("domain_registry").DomainConfigurationError
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="own-routes-")))

    def published_site(self, root, slug="own-unit-site"):
        site = root / slug
        release = site / "releases" / ("000000000001-" + "a" * 40)
        release.mkdir(parents=True)
        (release / "index.html").write_bytes(b"Own isolated preview")
        (site / "current").symlink_to("releases/" + release.name, target_is_directory=True)
        return site, release

    def test_preview_ingress_accepts_only_dns_slugs_and_preview_host(self):
        for slug in ["a", "own-unit-site", "a" * 63]:
            with self.subTest(valid=slug):
                ingress = self.preview.preview_ingress(slug)
                self.assertEqual(ingress["spec"]["rules"][0]["host"], "vorschau." + slug + ".bievjucs-websites.de")
                self.assertEqual(ingress["metadata"]["labels"]["website-project.io/managed-by"], "preview-controller")
        for slug in [None, "", "a" * 64, "../outside", "bad.site", "Own-Site", "-bad", "bad-", "bad--site"]:
            with self.subTest(invalid=slug), self.assertRaises(ValueError):
                self.preview.preview_ingress(slug)

    def test_preview_tree_requires_pinned_local_release(self):
        self.published_site(self.root)
        (self.root / ".ignored").touch()
        for number in ("01", "02", "03"):
            (self.root / f"target-mock-site-{number}-original").mkdir()
        (self.root / "half-prepared").mkdir()
        self.assertEqual(self.preview.published_slugs(self.root), ["own-unit-site"])
        for index, mutation in enumerate(["relative-escape", "regular-current", "linked-release", "missing-index"]):
            with self.subTest(mutation=mutation):
                root = self.root / f"case-{index}"
                root.mkdir()
                site, release = self.published_site(root)
                if mutation in {"relative-escape", "regular-current"}:
                    (site / "current").unlink()
                    if mutation == "relative-escape":
                        (site / "current").symlink_to("../outside")
                    else:
                        (site / "current").write_text("invalid")
                elif mutation == "linked-release":
                    release.rename(site / "saved-release")
                    release.symlink_to(site / "saved-release", target_is_directory=True)
                else:
                    (release / "index.html").unlink()
                with self.assertRaises(ValueError):
                    self.preview.published_slugs(root)

    def test_preview_reconciliation_preserves_foreign_resources_and_is_idempotent(self):
        self.published_site(self.root)
        desired = self.preview.preview_ingress("own-unit-site")
        old = self.preview.preview_ingress("old-own-site")
        foreign = {"metadata": {"name": "foreign-resource", "labels": {"website-project.io/managed-by": "another-controller"}}}
        resources, commands = [old, foreign], []

        def transport(arguments, value=None):
            commands.append((arguments, value))
            return json.dumps({"items": resources}) if arguments[0] == "get" else "{}"

        self.assertEqual(self.preview.reconcile_previews(self.root, transport), {"published_previews": 1, "applied": 1, "removed": 1})
        self.assertEqual([args[2] for args, _ in commands if args[0] == "delete"], [old["metadata"]["name"]])
        resources, commands = [desired, foreign], []
        self.assertEqual(self.preview.reconcile_previews(self.root, transport), {"published_previews": 1, "applied": 0, "removed": 0})
        self.assertEqual(len(commands), 1)
        collision = {**desired, "metadata": {**desired["metadata"], "labels": {"website-project.io/managed-by": "another-controller"}}}
        resources, commands = [collision], []
        with self.assertRaises(ValueError):
            self.preview.reconcile_previews(self.root, transport)
        self.assertEqual(len(commands), 1)

    def test_domain_status_rejects_stale_conflicting_and_removed_generation(self):
        owner, record = "a" * 64, domain_record()
        self.status.save_status(self.root, owner, record, "b" * 40, "APPLIED")
        self.status.verify_generation(self.root, owner, record)
        for changes in [{"generation": 0}, {"hostname": "different.example.org"}]:
            with self.subTest(changes=changes), self.assertRaises(self.error):
                self.status.verify_generation(self.root, owner, {**record, **changes})
        newer = {**record, "generation": 2}
        self.status.save_status(self.root, owner, newer, "c" * 40, "REMOVED")
        with self.assertRaises(self.error):
            self.status.verify_generation(self.root, owner, newer)
        self.status.verify_generation(self.root, owner, {**newer, "generation": 3})
        (self.root / (owner + ".json")).chmod(0o666)
        with self.assertRaises(self.error):
            self.status.read_status(self.root, owner)

    def test_owned_route_files_are_atomic_idempotent_and_reject_links(self):
        path = self.files.route_file(self.root)
        self.assertEqual(self.files.current_routes(path), {})
        owner, hostname = "a" * 64, "own-unit-shop.example.org"
        routes = {"customer-" + owner: self.files.domain_route(hostname)}
        self.files.write_routes(path, routes)
        self.assertEqual(self.files.current_routes(path), {owner: hostname})
        original = (path.stat().st_ino, path.stat().st_mtime_ns, path.read_bytes())
        self.files.write_routes(path, routes)
        self.assertEqual((path.stat().st_ino, path.stat().st_mtime_ns, path.read_bytes()), original)
        saved = self.root / "saved.json"
        path.rename(saved)
        path.symlink_to(saved)
        with self.assertRaises(self.error):
            self.files.current_routes(path)
        self.assertEqual(saved.read_bytes(), original[2])
        self.root.chmod(0o777)
        with self.assertRaises(self.error):
            self.files.route_file(self.root)
        self.root.chmod(0o700)
