from unittest import TestCase

from app.rebuild_static_aliases import original_alias_entries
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
