import shutil

from integration.website_node_fixtures import WebsiteNodeCase


class ActualWebsiteSelectionCases(WebsiteNodeCase):
    def test_actual_empty_customer_repository_and_last_removed_site_produce_no_spurious_builds(self):
        first = self.commit()
        with self.subTest(empty_initial_repository=True):
            self.selection("0" * 40, first, [])
        self.site("own-a")
        existing = self.commit()
        shutil.rmtree(self.workspace / "all_websites")
        removed = self.commit()
        with self.subTest(last_site_removed=True):
            self.selection(existing, removed, [])
        self.write("own-unrelated.txt", "Still no customer websites\n")
        after = self.commit()
        with self.subTest(unrelated_commit_without_customer_websites=True):
            self.selection(removed, after, [])

    def test_actual_git_selection_keeps_direct_new_deleted_and_unrelated_website_changes_separate(self):
        self.site("own-a")
        self.site("own-b")
        before = self.commit()
        with self.subTest(no_changes=True):
            self.selection(before, before, [])
        self.write("all_websites/own-a/main.ts", 'export const ownWebsite = "Own changed A";\n')
        after = self.commit()
        with self.subTest(direct_change=True):
            self.selection(before, after, ["own-a"])
        before = after
        (self.workspace / "all_websites/own-a/style.css").unlink()
        after = self.commit()
        with self.subTest(deleted_own_file=True):
            self.selection(before, after, ["own-a"])
        before = after
        self.write("own-unrelated.txt", "Own unrelated root input\n")
        after = self.commit()
        with self.subTest(unrelated_change=True):
            self.selection(before, after, [])
        before = after
        self.site("own-c")
        after = self.commit()
        with self.subTest(new_website=True):
            self.selection(before, after, ["own-c"])
        before = after
        shutil.rmtree(self.workspace / "all_websites/own-a")
        after = self.commit()
        with self.subTest(removed_site_does_not_select_other_sites=True):
            self.selection(before, after, [])

    def test_actual_transitive_selection_follows_typescript_css_media_cycles_and_nested_html_without_unused_dependencies(self):
        self.site("own-a")
        self.site("own-b")
        self.write("all_websites/own-a/main.ts", 'import "../../shared/a.ts?raw#own"; import "../../shared/both";\n')
        self.write("all_websites/own-b/main.ts", 'import "../../shared/both";\n')
        self.write("shared/a.ts", 'import "./deep";\n')
        self.write("shared/deep.ts", "export const ownDeep = 1;\n")
        self.write("shared/both.ts", "export const ownBoth = 1;\n")
        self.write("shared/unused.ts", "export const ownUnused = 1;\n")
        self.write("all_websites/own-a/style.css", '@import "../../shared/a.css";\n')
        self.write("shared/a.css", '@import "./cycle.css"; body { background: url("./own-media.svg?v=1#part"); }\n')
        self.write("shared/cycle.css", '@import "./a.css";\n')
        self.write("shared/own-media.svg", '<svg xmlns="http://www.w3.org/2000/svg"></svg>\n')
        self.write("all_websites/own-a/pages/nested.html", '<script src="../../../shared/nested.ts?raw#own"></script>\n')
        self.write("shared/nested.ts", "export const ownNested = 1;\n")
        before = self.commit()
        for name, content, selected in [
            ("shared/unused.ts", "export const ownUnused = 2;\n", []),
            ("shared/deep.ts", "export const ownDeep = 2;\n", ["own-a"]),
            ("shared/own-media.svg", '<svg xmlns="http://www.w3.org/2000/svg"><title>Own new image</title></svg>\n', ["own-a"]),
            ("shared/nested.ts", "export const ownNested = 2;\n", ["own-a"]),
            ("shared/both.ts", "export const ownBoth = 2;\n", ["own-a", "own-b"]),
        ]:
            self.write(name, content)
            after = self.commit()
            with self.subTest(changed_dependency=name):
                self.selection(before, after, selected)
            before = after

    def test_actual_common_toolchain_selection_and_first_push_select_every_existing_site(self):
        self.site("own-a")
        self.site("own-b")
        self.write("scripts/site-scope.ts", "export const ownHistoricalScope = true;\n")
        before = self.commit()
        with self.subTest(first_push=True):
            self.selection("0" * 40, before, ["own-a", "own-b"])
        self.write("scripts/site-scope.ts", (self.scripts / "site-scope.ts").read_text())
        after = self.commit()
        with self.subTest(actual_transitive_build_dependency=True):
            self.selection(before, after, ["own-a", "own-b"])
        for name, content in [
            ("package.json", '{"type":"module","ownRevision":2}\n'),
            ("tsconfig.json", '{"compilerOptions":{"moduleResolution":"Bundler","strict":true}}\n'),
        ]:
            before = after
            self.write(name, content)
            after = self.commit()
            with self.subTest(common_configuration=name):
                self.selection(before, after, ["own-a", "own-b"])

    def test_actual_selection_rejects_invalid_commit_arguments_and_linked_website_entries_without_partial_success(self):
        self.site("own-a")
        before = self.commit()
        for value in ["", "HEAD", "a" * 39, "A" * 40, "x" * 40]:
            with self.subTest(invalid_commit=value):
                self.assertIn("Commit-SHAs erforderlich", self.node_cli("affected.ts", value, before, success=False))
                self.assertEqual(self.git("status", "--porcelain"), "")
        foreign = self.root / "own-foreign-pages"
        foreign.mkdir()
        (foreign / "index.html").write_text("Own private sentinel must not become selected output")
        (self.workspace / "all_websites/own-a/linked").symlink_to(foreign, target_is_directory=True)
        after = self.commit()
        with self.subTest(linked_website_entry=True):
            error = self.node_cli("affected.ts", before, after, success=False)
            self.assertIn("Website-Dateien dürfen keine Symlinks sein", error)
            self.assertNotIn("Own private sentinel", error)
            self.assertEqual((foreign / "index.html").read_text(), "Own private sentinel must not become selected output")
