from unittest import TestCase

from app.generation_capacity import generation_capacity
from app.generation_scope import generation_paths
from app.rebuild_static_aliases import original_alias_entries, static_alias_link_issues
from app.source_brief import repair_source
from app.source_routes import page_routes


class RebuildAliasCases(TestCase):
    def test_directory_aliases_link_to_their_own_canonical_page_at_the_correct_depth(self):
        source = {
            "pages": [
                {"url": "https://site.test/", "aliases": ["https://site.test/de", "https://site.test/de/"]},
                {"url": "https://site.test/en/", "aliases": ["https://site.test/home/en", "https://site.test/info.html"]},
            ]
        }
        plans = original_alias_entries(source, page_routes(source))
        self.assertEqual({entry["relative_target"] for entry in plans[0]["entries"]}, {"../index.html"})
        self.assertEqual(
            {entry["file"]: entry["relative_target"] for entry in plans[1]["entries"]},
            {"en/index.html": "../pages/page-2.html", "home/en/index.html": "../../pages/page-2.html", "info.html": "pages/page-2.html"},
        )

    def test_ambiguous_reserved_and_foreign_paths_do_not_receive_a_static_entry(self):
        url = "https://site.test/"
        aliases = ["shared", "assets/image", "bad/../target", "pages/page-2.html", "__preview/enter", "foo.php?id=1", "a/index.html", "x"]
        source = {
            "pages": [
                {"url": url, "aliases": [*(url + value for value in aliases), "https://other.test/not-own"]},
                {"url": url + "shared?key=2", "aliases": [url + "a", url + "x/index.html"]},
            ]
        }
        plans = original_alias_entries(source, page_routes(source))
        self.assertNotIn(0, plans)

    def test_generation_and_repair_assign_the_alias_to_its_own_original(self):
        pages = [{"url": f"https://site.test/item-{index}", "aliases": [], "text": [], "links": []} for index in range(14)]
        pages[13]["aliases"] = ["https://site.test/en", "https://site.test/en/"]
        source = {"pages": pages, "source_url": pages[0]["url"]}
        state = {"static_alias_policy": 1, "source": source}
        paths = generation_paths(state, 13, 14)
        self.assertEqual(paths, ["pages/page-14.html", "en/index.html", "item-13/index.html"])
        self.assertEqual(generation_capacity(state, {})["required_html_files"], 16)
        self.assertEqual(generation_paths({"source": source}, 13, 14), ["pages/page-14.html"])
        feedback = {"issues": [{"path": "en/index.html"}]}
        self.assertIn(13, [entry["source_page_index"] for entry in repair_source(source, feedback, review=state)["pages"]])
        routes = page_routes(source)
        valid = {"links": [{"url": "https://website.invalid/pages/page-14.html", "text": "Weiter zum Angebot"}]}
        wrong = {"links": [{"url": "https://website.invalid/index.html", "text": "Startseite"}]}
        documents = {"item-13/index.html": valid, "en/index.html": wrong}
        self.assertEqual(list(static_alias_link_issues(state, source, routes, documents))[0]["source_page"], 13)
        documents["en/index.html"] = valid
        self.assertEqual(list(static_alias_link_issues(state, source, routes, documents)), [])
