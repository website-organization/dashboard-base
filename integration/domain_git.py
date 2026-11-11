import json
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from app.build_progress import JobLeaseLost
from app.database import database
from app.domain_progress import DomainSuperseded, publication_guard
from app.domain_repository import DomainRepositoryConflict
from app.runner_commands import RunnerCommandError
from integration.domain_fixtures import claim_domain, ready_domain
from integration.domain_git_fixtures import commit_domain_fixture, local_domain_repository
from integration.support import IntegrationCase


class ActualDomainGitCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        self.selected = ready_domain(self)
        claim_domain(self, self.selected)
        self.fixture = local_domain_repository(self, self.selected)

    def write(self, guard=None):
        return self.fixture.repository.write(self.fixture.owner, self.selected.record, guard or (lambda: publication_guard(self.selected.payload)))

    def test_actual_push_changes_only_owned_route_and_repetition_creates_no_commit(self):
        fixture = self.fixture
        foreign = fixture.git(fixture.remote, "rev-parse", "main:" + fixture.foreign)
        shared = fixture.git(fixture.remote, "rev-parse", "main:shared/keep.txt")
        commit = self.write()
        self.assertNotEqual(commit, fixture.before)
        self.assertEqual(json.loads(fixture.git(fixture.remote, "show", "main:" + fixture.filename)), self.selected.record)
        changed = fixture.git(fixture.remote, "diff", fixture.before, commit, "--name-only").splitlines()
        self.assertEqual(changed, [fixture.filename])
        self.assertEqual(self.write(), commit)
        self.assertEqual(fixture.git(fixture.remote, "rev-parse", "main"), commit)
        self.assertEqual(fixture.git(fixture.remote, "rev-parse", "main:" + fixture.foreign), foreign)
        self.assertEqual(fixture.git(fixture.remote, "rev-parse", "main:shared/keep.txt"), shared)

    def test_superseded_generation_and_expired_lease_cannot_push_or_claim_idempotent_success(self):
        selected, fixture = self.selected, self.fixture
        selected.domain.publish_generation += 1
        database.session.commit()
        with self.assertRaises(DomainSuperseded):
            self.write()
        self.assertEqual(fixture.git(fixture.remote, "rev-parse", "main"), fixture.before)
        selected.domain.publish_generation -= 1
        database.session.commit()
        commit = self.write()
        selected.job.lease_until = datetime.now(UTC) - timedelta(seconds=1)
        database.session.commit()
        with self.assertRaises(JobLeaseLost):
            self.write()
        self.assertEqual(fixture.git(fixture.remote, "rev-parse", "main"), commit)

    def test_newer_or_conflicting_existing_generation_never_gets_overwritten(self):
        fixture, record = self.fixture, self.selected.record
        disabled = {**record, "enabled": False, "artifact": None, "capacity": None}
        for existing in [{**disabled, "generation": record["generation"] + 1}, {**disabled, "hostname": "different.example.org"}]:
            before = commit_domain_fixture(fixture, existing)
            with self.subTest(existing=existing), self.assertRaises(DomainRepositoryConflict):
                self.write()
            self.assertEqual(fixture.git(fixture.remote, "rev-parse", "main"), before)
            self.assertEqual(json.loads(fixture.git(fixture.remote, "show", "main:" + fixture.filename)), existing)

    def test_malformed_duplicate_oversized_or_linked_register_fails_before_push(self):
        fixture = self.fixture
        for content in ["{", '{"version":2,"version":2}', {"version": []}, "x" * 4097]:
            before = commit_domain_fixture(fixture, content)
            with self.subTest(content_type=type(content).__name__), self.assertRaises(DomainRepositoryConflict):
                self.write()
            self.assertEqual(fixture.git(fixture.remote, "rev-parse", "main"), before)
        target = fixture.seed / fixture.filename
        target.unlink()
        protected = self.directory / "own-protected.txt"
        protected.write_text("Own protected bytes must remain")
        target.symlink_to(protected)
        fixture.git(fixture.seed, "add", "--", fixture.filename)
        fixture.git(fixture.seed, "commit", "--quiet", "-m", "Own invalid link fixture")
        fixture.git(fixture.seed, "push", "--quiet", "origin", "main")
        before = fixture.git(fixture.remote, "rev-parse", "main")
        with self.assertRaises(DomainRepositoryConflict):
            self.write()
        self.assertEqual(fixture.git(fixture.remote, "rev-parse", "main"), before)
        self.assertEqual(protected.read_text(), "Own protected bytes must remain")

    def test_actual_non_fast_forward_retries_preserve_concurrent_foreign_changes(self):
        fixture, guards = self.fixture, []

        @contextmanager
        def competing():
            with publication_guard(self.selected.payload):
                guards.append(True)
                if len(guards) == 1:
                    (fixture.seed / "shared/keep.txt").write_text("Own concurrent change must remain")
                    fixture.git(fixture.seed, "add", "shared/keep.txt")
                    fixture.git(fixture.seed, "commit", "--quiet", "-m", "Own concurrent update")
                    fixture.git(fixture.seed, "push", "--quiet", "origin", "main")
                yield

        commit = self.write(competing)
        self.assertEqual(len(guards), 2)
        self.assertEqual(fixture.git(fixture.remote, "rev-parse", "main"), commit)
        self.assertEqual(fixture.git(fixture.remote, "show", "main:shared/keep.txt"), "Own concurrent change must remain")
        self.assertEqual(json.loads(fixture.git(fixture.remote, "show", "main:" + fixture.filename)), self.selected.record)

    def test_repeated_actual_push_conflicts_are_bounded_and_never_overwrite_remote(self):
        fixture, guards = self.fixture, []

        @contextmanager
        def competing():
            with publication_guard(self.selected.payload):
                guards.append(True)
                (fixture.seed / "shared/keep.txt").write_text("Own concurrent generation " + str(len(guards)))
                fixture.git(fixture.seed, "add", "shared/keep.txt")
                fixture.git(fixture.seed, "commit", "--quiet", "-m", "Own competing update")
                fixture.git(fixture.seed, "push", "--quiet", "origin", "main")
                yield

        with self.assertRaises(RunnerCommandError):
            self.write(competing)
        self.assertEqual(len(guards), 3)
        self.assertEqual(fixture.git(fixture.remote, "show", "main:shared/keep.txt"), "Own concurrent generation 3")
        self.assertNotIn(fixture.filename, fixture.git(fixture.remote, "ls-tree", "-r", "--name-only", "main").splitlines())
