from integration.website_node_fixtures import WebsiteNodeCase


class ActualWebsiteSequenceCases(WebsiteNodeCase):
    def test_actual_release_sequence_counts_exact_requested_commit_and_merge_history_without_changing_git(self):
        self.site("own-a")
        first = self.commit()
        with self.subTest(initial_commit=True):
            self.assertEqual(self.node_cli("release-sequence.ts", first).strip(), "1")
        self.git("checkout", "-b", "own-feature")
        self.write("own-feature.txt", "Own feature revision\n")
        feature = self.commit()
        self.git("checkout", "main")
        self.write("own-main.txt", "Own main revision\n")
        second = self.commit()
        self.git("merge", "--no-ff", "--no-edit", "own-feature")
        merged = self.git("rev-parse", "HEAD")
        for revision, expected in [(first, "1"), (feature, "2"), (second, "2"), (merged, "4")]:
            with self.subTest(commit=revision):
                self.assertEqual(self.node_cli("release-sequence.ts", revision).strip(), expected)
                self.assertEqual(self.git("status", "--porcelain"), "")
                self.assertEqual(self.git("rev-parse", "HEAD"), merged)

    def test_actual_release_sequence_rejects_invalid_or_shallow_history_instead_of_inventing_publish_order(self):
        self.site("own-a")
        first = self.commit()
        for revision in ["", "HEAD", "a" * 39, "A" * 40, "x" * 40]:
            with self.subTest(invalid_commit=revision):
                self.assertIn("Eindeutige Commit-SHA erforderlich", self.node_cli("release-sequence.ts", revision, success=False))
        self.write("own-second.txt", "Own second revision\n")
        second = self.commit()
        clone = self.root / "own-shallow-clone"
        self.git("clone", "--depth", "1", self.workspace.as_uri(), str(clone))
        with self.subTest(actual_shallow_clone=True):
            self.assertEqual(self.git("rev-parse", "--is-shallow-repository", directory=clone), "true")
            self.assertEqual(self.git("rev-list", "--count", "HEAD", directory=clone), "1")
            error = self.node_cli("release-sequence.ts", second, success=False, directory=clone)
            self.assertIn("Vollständige Git-Historie", error)
            self.assertEqual(self.git("status", "--porcelain", directory=clone), "")
            self.assertEqual(self.node_cli("release-sequence.ts", first).strip(), "1")
            self.assertEqual(self.node_cli("release-sequence.ts", second).strip(), "2")
