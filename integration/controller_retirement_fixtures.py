import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from app.controller_test_source import controller_module
from app.test_cases.controller_values import archive_package, artifact


class ControllerRetirementCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory(prefix="own-controller-retirement-")))
        self.retirement = controller_module("mock_retirement")
        self.archive_rules = controller_module("production_archive")
        self.error = controller_module("domain_registry").DomainConfigurationError

    def fixture(self, name):
        root = self.root / name
        root.mkdir(mode=0o700)
        storage, state = root / "storage", root / "state"
        for path in [storage, state, state / "artifacts"]:
            path.mkdir(mode=0o700)
        foreign = storage / "own-real-customer"
        foreign.mkdir(mode=0o700)
        (foreign / "index.html").write_bytes(b"Own unrelated customer must remain")
        return SimpleNamespace(root=root, storage=storage, state=state, foreign=foreign)

    def add_site(self, fixture, slug="target-mock-site-01"):
        archive, descriptor = archive_package(fixture.root, descriptor=artifact(slug=slug))
        site = fixture.storage / slug
        releases = site / "releases"
        release = releases / ("000000000001-" + "a" * 40)
        for path in [site, releases, release]:
            path.mkdir(mode=0o755)
        files = self.archive_rules.extract_archive(archive, release, descriptor)
        manifest = fixture.state / "artifacts" / (slug + "-" + release.name + ".json")
        manifest.write_text(json.dumps({"artifact": descriptor, "files": files}))
        manifest.chmod(0o600)
        return SimpleNamespace(site=site, releases=releases, release=release, descriptor=descriptor, manifest=manifest)

    def assert_foreign_preserved(self, fixture):
        self.assertEqual((fixture.foreign / "index.html").read_bytes(), b"Own unrelated customer must remain")
