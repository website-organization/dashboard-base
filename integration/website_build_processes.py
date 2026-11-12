import shutil

from integration.website_build_fixtures import WebsiteBuildCase


class ActualWebsiteBuildCases(WebsiteBuildCase):
    def test_actual_selective_builds_bind_exact_source_and_release_and_keep_other_website_outputs_unchanged(self):
        self.build_site("own-a")
        self.build_site("own-b")
        self.write("all_websites/own-a/pages/nested.html", "<!doctype html><html><body><h1>Own nested page</h1></body></html>\n")
        first = self.commit()
        self.build("own-b", first, 1)
        foreign = self.output_hashes("own-b")
        self.build()
        with self.subTest(unversioned_build=True):
            self.assertIn("index.html", self.output_hashes("own-a"))
            self.assertIn("pages/nested.html", self.output_hashes("own-a"))
            self.assertNotIn(".website-release.json", self.output_hashes("own-a"))
        self.build("own-a", first, 1)
        with self.subTest(initial_release=True):
            self.assert_receipt("own-a", first, 1)
        self.write("dist/own-a/obsolete-own-output.txt", "Own obsolete output\n")
        self.write("all_websites/own-a/style.css", "body { color: navy; }\n")
        second = self.commit()
        self.selection(first, second, ["own-a"])
        self.build("own-a", second, 2)
        with self.subTest(selective_new_release=True):
            self.assert_receipt("own-a", second, 2)
            self.assertNotIn("obsolete-own-output.txt", self.output_hashes("own-a"))
            self.assertEqual(self.output_hashes("own-b"), foreign)
            self.assert_receipt("own-b", first, 1)
            self.assertEqual(self.git("status", "--porcelain"), "")

    def test_actual_release_build_rejects_dirty_new_wrong_commit_or_sequence_without_emitting_a_false_receipt(self):
        self.build_site("own-a")
        first = self.commit()
        for name, value in [("main.ts", "export const ownChanged = true;\n"), ("new-own.txt", "Own untracked addition\n")]:
            with self.subTest(dirty_source=name):
                path = self.write("all_websites/own-a/" + name, value)
                original = self.git("status", "--porcelain")
                self.assertIn("Veröffentlichungsquelle stimmt nicht", self.build(commit=first, sequence=1, success=False))
                self.assertNotIn(".website-release.json", self.output_hashes("own-a"))
                self.assertEqual(self.git("status", "--porcelain"), original)
                if name == "main.ts":
                    self.git("restore", "--", "all_websites/own-a/main.ts")
                else:
                    path.unlink()
        self.write("own-next.txt", "Own unrelated second revision\n")
        second = self.commit()
        with self.subTest(wrong_head=True):
            self.assertIn("Veröffentlichungsquelle stimmt nicht", self.build(commit=first, sequence=1, success=False))
            self.assertNotIn(".website-release.json", self.output_hashes("own-a"))
        with self.subTest(wrong_sequence=True):
            self.assertIn("Veröffentlichungsfolge stimmt nicht", self.build(commit=second, sequence=1, success=False))
            self.assertNotIn(".website-release.json", self.output_hashes("own-a"))
        with self.subTest(corrected_exact_version=True):
            self.build(commit=second, sequence=2)
            self.assert_receipt("own-a", second, 2)

    def test_actual_build_validates_slug_missing_site_command_port_and_release_arguments_before_removing_previous_output(self):
        self.build_site("own-a")
        first = self.commit()
        self.build(commit=first, sequence=1)
        previous = self.output_hashes("own-a")
        for slug in ["", "../own-a", "Own-A", "own--a", "own_a"]:
            with self.subTest(slug=slug):
                self.assertIn("Ungültiger Website-Slug", self.node_cli("site.ts", "build", slug, success=False))
        for port in ["1023", "65536", "1.5", "not-a-port"]:
            with self.subTest(port=port):
                self.assertIn("Ungültiger Vorschau-Port", self.build(success=False, environment={"SITE_PREVIEW_PORT": port}))
        for commit, sequence, message in [
            (first, None, "gemeinsam angeben"),
            (None, 1, "gemeinsam angeben"),
            ("A" * 40, 1, "Ungültige Release-Version"),
            (first, "1.5", "Ungültige Release-Version"),
        ]:
            with self.subTest(commit=commit, sequence=sequence):
                self.assertIn(message, self.build(commit=commit, sequence=sequence, success=False))
        self.assertIn("Unbekannter Befehl", self.node_cli("site.ts", "unknown", "own-a", success=False))
        self.assertEqual(self.output_hashes("own-a"), previous)
        for port in ["1024", "65535"]:
            with self.subTest(valid_port=port):
                self.build(commit=first, sequence=1, environment={"SITE_PREVIEW_PORT": port})
                self.assert_receipt("own-a", first, 1)
        shutil.rmtree(self.workspace / "all_websites")
        with self.subTest(empty_customer_repository=True):
            error = self.build(success=False)
            self.assertIn("Website fehlt", error)
            self.assertNotIn("ENOENT", error)
            self.assertEqual(self.output_hashes("own-a"), previous)
