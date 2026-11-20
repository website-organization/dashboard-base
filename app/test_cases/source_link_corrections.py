from copy import deepcopy

from app.rebuild_scope_policy import bound_scope_instructions, rebuild_scope_instructions
from app.source_function_inventory import inventory_digest
from app.source_link_corrections import original_link_corrections
from app.source_preservation import check_source_preservation
from app.source_routes import page_routes, routed_address
from app.test_cases.source_fixtures import SourceCase, source_page, viewport


class SourceLinkCorrectionCases(SourceCase):
    broken = "https://own-source.example.invalid/undefined/"

    def source(self):
        content = '<a href="' + self.broken + '">own-source.example.invalid</a>'
        return {"pages": [source_page(content)], "unavailable_pages": [{"url": self.broken, "status": 404}]}

    def test_only_proven_malformed_self_domain_links_route_to_the_captured_homepage_without_changing_source(self):
        source = self.source()
        original = deepcopy(source)
        correction = original_link_corrections(source)
        self.assertEqual(len(correction), 1)
        self.assertEqual(correction[0]["original_status"], 404)
        self.assertEqual(correction[0]["source_page"], 0)
        self.assertEqual(correction[0]["link_index"], 0)
        self.assertEqual(correction[0]["target"], source["pages"][0]["url"])
        self.assertEqual(page_routes(source)[self.broken], "index.html")
        self.assertEqual(routed_address(self.broken, page_routes(source)), "https://website.invalid/index.html")
        self.files({"index.html": viewport + '<a href="index.html">own-source.example.invalid</a>'})
        self.assertEqual(check_source_preservation(self.workspace, source)["original_links"], "PASSED")
        self.assertEqual(source, original)

    def test_missing_or_temporary_failure_is_never_treated_as_a_permanent_original_defect(self):
        for status in [None, 200, 403, 429, 500, 503]:
            with self.subTest(status=status):
                source = self.source()
                source["unavailable_pages"] = [] if status is None else [{"url": self.broken, "status": status}]
                self.assertEqual(original_link_corrections(source), [])
                self.assertNotIn(self.broken, page_routes(source))
        source = self.source()
        source["unavailable_pages"][0]["status"] = 410
        self.assertEqual(original_link_corrections(source)[0]["original_status"], 410)

    def test_other_missing_pages_external_links_queries_or_labels_remain_unresolved(self):
        for address, label in [
            ("https://own-source.example.invalid/missing/", "own-source.example.invalid"),
            ("https://external.example.invalid/undefined/", "external.example.invalid"),
            (self.broken + "?own=1", "own-source.example.invalid"),
            (self.broken + "#own", "own-source.example.invalid"),
            (self.broken, "Produktinformationen"),
            ("http://own-source.example.invalid/undefined/", "own-source.example.invalid"),
        ]:
            with self.subTest(address=address, label=label):
                source = self.source()
                source["pages"][0]["links"][0].update(url=address, text=label)
                source["unavailable_pages"] = [{"url": address, "status": 404}]
                self.assertEqual(original_link_corrections(source), [])
                self.assertNotIn(address, page_routes(source))

    def test_existing_pages_and_non_home_initial_documents_are_never_reassigned(self):
        source = self.source()
        source["pages"].append(source_page("<p>Eigene erreichbare Informationen</p>", self.broken))
        self.assertEqual(original_link_corrections(source), [])
        self.assertEqual(page_routes(source)[self.broken], "pages/page-2.html")
        for url in ["https://own-source.example.invalid/contact", "https://own-source.example.invalid/?lang=en"]:
            with self.subTest(url=url):
                source = self.source()
                source["pages"][0]["url"] = url
                self.assertEqual(original_link_corrections(source), [])

    def test_correction_is_scoped_and_its_planning_rule_is_bound_to_the_exact_evidence(self):
        source = self.source()
        source["pages"].append(source_page("<p>Kontakt</p>", "https://own-source.example.invalid/contact"))
        self.assertEqual(original_link_corrections(source, 1), [])
        self.assertEqual(rebuild_scope_instructions({}), "")
        context = {"original_link_corrections": original_link_corrections(source, 0)}
        instructions = rebuild_scope_instructions(context)
        self.assertIn("REVISE", instructions)
        context["scope_policy_sha256"] = inventory_digest(instructions)
        self.assertEqual(bound_scope_instructions(context), instructions)
        context["scope_policy_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            bound_scope_instructions(context)
