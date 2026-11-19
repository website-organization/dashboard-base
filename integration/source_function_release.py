from app.agent_workspace import agent_workspace
from app.preview_release import prepare_checked_release
from app.source_function_components import shared_function_components
from app.source_function_inventory import inventory_digest
from app.source_function_plan import prepare_source_function_plans
from app.test_cases.source_fixtures import source_page
from integration.preview_release_fixtures import PreviewReleaseCase


class FunctionReleaseRebaseCases(PreviewReleaseCase):
    def test_real_rebase_refreshes_changed_shared_function_dependencies_before_building_the_current_commit(self):
        with self.repository() as repository:
            original = (repository.site / "index.html").read_text()
            self.progress.save("PREPARED", source={"pages": [source_page(original)]}, source_function_policy=1)
            with agent_workspace(repository.slug, repository.site) as workspace:
                first = prepare_source_function_plans(self.progress, workspace, shared_function_components(repository.root))
            shared = self.seed / "shared"
            shared.mkdir(exist_ok=True)
            (shared / "own-rebase.ts").write_text("export const own = 2;")
            remote = self.commit_seed("Own concurrent shared component change")
            commit = self.publish(repository, validate=lambda value: prepare_checked_release(self.progress, repository, value))
            current = self.progress.state["function_planning"]
            self.assertNotEqual(current["website_sha256"], first["website_sha256"])
            self.assertEqual(current["components_sha256"], inventory_digest(shared_function_components(repository.root)))
            self.assertEqual(repository.git("merge-base", commit, remote), remote)
            self.assertEqual(self.progress.state["validated_release"]["commit"], commit)
            self.assertEqual(self.remote_content("all_websites/" + repository.slug + "/index.html"), original)
            self.assertTrue(current["complete"])
