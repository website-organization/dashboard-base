import shutil

from app.agent_files import AgentFileError
from app.agent_workspace import AgentWorkspace
from app.website_validation import SiteValidationError
from integration.build_fixtures import ActualBuildCase


class ActualBuildRepositoryCases(ActualBuildCase):
    def test_real_dependency_fingerprint_skips_unchanged_setup_and_recovers_missing_tool(self):
        with self.repository(changed=False) as repository:
            repository.prepare()
            fingerprint = repository.prepared_dependencies
            repository.prepare()
            self.assertEqual((repository.root / ".fixture-events").read_text().splitlines(), ["setup"])
            self.assertEqual(repository.prepared_dependencies, fingerprint)
            (repository.root / ".venv/bin/ruff").unlink()
            repository.prepare()
            shutil.rmtree(repository.root / "node_modules")
            repository.prepare()
            self.assertEqual((repository.root / ".fixture-events").read_text().splitlines(), ["setup"] * 3)

    def test_actual_selective_build_requires_nonempty_regular_entry_file(self):
        with self.repository() as repository:
            result = repository.check_build()
            self.assertEqual(result, {"lint": "PASSED", "selective_build": "PASSED", "browser": "PENDING"})
            (repository.site / "index.html").write_bytes(b"")
            with self.assertRaises(AgentFileError):
                repository.check_build()
            (repository.site / "index.html").write_text("Own generated website")
            entry = repository.root / "dist" / self.customer.slug / "index.html"
            entry.unlink()
            output = repository.site / "own-build-output.html"
            output.write_text("Own temporary output")
            entry.symlink_to(output)
            with self.assertRaises(AgentFileError):
                repository.check_build()

    def test_real_lint_failure_exposes_scoped_diagnostics_and_never_pushes(self):
        script = self.seed / "scripts" / "own-check.py"
        script.parent.mkdir()
        script.write_text(
            'import sys\nprint("all_websites/" + sys.argv[1] + "/index.html")\nprint("  2:4 error Own failure html-rule")\nraise SystemExit(1)\n'
        )
        with (self.seed / "justfile").open("a") as output:
            output.write("\nfail-own-check slug:\n    python3 scripts/own-check.py {{slug}}\n")
        self.commit_seed("Own deliberately failing checker")
        before = self.source.git(self.source.remote, "rev-parse", "main")
        with self.repository() as repository:
            with self.assertRaises(SiteValidationError) as failed:
                self.publish(repository, validate=lambda commit: repository.check_command("lint", ["just", "fail-own-check", self.customer.slug]))
            self.assertEqual(
                failed.exception.feedback, {"step": "lint", "issues": [{"path": "index.html", "code": "html-rule", "line": 2, "column": 4}]}
            )
        self.assertEqual(self.source.git(self.source.remote, "rev-parse", "main"), before)

    def test_workspace_replacement_removes_only_own_obsolete_files_and_rejects_wrong_slug(self):
        workspace = AgentWorkspace(self.directory / "own-workspace", self.customer.slug)
        (workspace.site / "index.html").write_text("Own transferred bytes")
        (workspace.site / "style.css").write_text("body {}")
        with self.repository() as repository:
            (repository.site / "obsolete.txt").write_text("Own obsolete content")
            repository.receive(workspace)
            self.assertEqual(repository.site.joinpath("index.html").read_text(), "Own transferred bytes")
            self.assertFalse((repository.site / "obsolete.txt").exists())
            self.assertEqual((repository.root / "shared/keep.txt").read_text(), "Shared fixture must remain")
            other = AgentWorkspace(self.directory / "foreign-workspace", "own-other")
            with self.assertRaises(AgentFileError):
                repository.receive(other)
            self.assertEqual(repository.site.joinpath("index.html").read_text(), "Own transferred bytes")

    def test_linked_workspace_content_is_rejected_before_existing_website_is_removed(self):
        workspace = AgentWorkspace(self.directory / "own-workspace", self.customer.slug)
        protected = self.directory / "own-protected.txt"
        protected.write_text("Own protected bytes")
        (workspace.site / "index.html").symlink_to(protected)
        with self.repository() as repository:
            with self.assertRaises(AgentFileError):
                repository.receive(workspace)
            self.assertEqual((repository.site / "index.html").read_text(), "Own generated website")
        self.assertEqual(protected.read_text(), "Own protected bytes")
