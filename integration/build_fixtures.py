import secrets
from contextlib import contextmanager

from flask import g

from app.build_fencing import build_publication_guard
from app.build_progress import BuildProgress
from app.database import database
from app.models import WebsiteBuild
from app.queue import claim, enqueue
from app.repository_publish import publish_build
from app.website_repository import website_repository
from integration.fixtures import approved_customer
from integration.retirement_fixtures import local_source_repository
from integration.support import IntegrationCase


class ActualBuildCase(IntegrationCase):
    fixture_slug = None

    def setUp(self):
        super().setUp()
        self.customer = approved_customer(1)
        self.customer.slug = self.fixture_slug or "own-build-" + secrets.token_hex(6)
        build = database.session.query(WebsiteBuild).one()
        build.id = 1_000_000_000 + secrets.randbelow(1_000_000_000)
        build.status, build.review, build.commit_sha = "PENDING", None, None
        database.session.commit()
        self.payload = {"build_id": build.id}
        self.job_id = enqueue("BUILD", "own-build-fixture", self.payload)
        database.session.commit()
        self.envelope = claim()
        self.assertEqual(self.envelope["id"], self.job_id)
        self.request_context = self.application.test_request_context()
        self.request_context.__enter__()
        self.addCleanup(self.request_context.__exit__, None, None, None)
        g.job_envelope = self.envelope
        self.progress = BuildProgress(self.payload)
        self.source = local_source_repository(self, self.customer.slug)
        self.seed = self.directory / "own-seed"
        entries = {
            "package.json": "{}\n",
            ".gitignore": ".venv/\nnode_modules/\ndist/\n.fixture-events\n",
            "justfile": (
                "setup:\n"
                "    mkdir -p node_modules .venv/bin\n"
                "    touch .venv/bin/ruff\n"
                "    printf 'setup\\n' >> .fixture-events\n\n"
                "lint-changed:\n"
                "    printf 'lint:%s\\n' \"${LINT_BASE_SHA:-none}\" >> .fixture-events\n\n"
                "build-site slug:\n"
                "    mkdir -p dist/{{slug}}\n"
                "    cp all_websites/{{slug}}/index.html dist/{{slug}}/index.html\n"
            ),
        }
        for name, content in entries.items():
            (self.seed / name).write_text(content)
        self.commit_seed("Own deterministic repository toolchain")
        self.source.before = self.source.git(self.source.remote, "rev-parse", "main")

    def commit_seed(self, message, marker=None):
        self.source.git(self.seed, "add", "-A")
        self.source.git(self.seed, "commit", "--quiet", "-m", message + ("\n\n" + marker if marker else ""))
        self.source.git(self.seed, "push", "--quiet", "origin", "main")
        return self.source.git(self.source.remote, "rev-parse", "main")

    @contextmanager
    def repository(self, changed=True):
        with website_repository(self.customer.slug, self.source.remote, directory=self.directory) as repository:
            if changed:
                (repository.site / "index.html").write_text("Own generated website")
            yield repository

    def publish(self, repository, guard=None, validate=None, before=None, save=None):
        return publish_build(
            repository,
            self.progress.marker,
            before or self.progress.verify,
            save or (lambda commit: self.progress.save("COMMITTED", commit_sha=commit)),
            validate or (lambda commit: repository.check_build()),
            guard or (lambda: build_publication_guard(self.progress)),
        )

    def remote_content(self, path):
        return self.source.git(self.source.remote, "show", "main:" + path)
