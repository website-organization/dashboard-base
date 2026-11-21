from unittest import TestCase

from app.original_catalogue_items import OriginalCatalogue
from app.rebuild_plan_context import RebuildContexts
from app.rebuild_prompt import compact_rebuild_context
from app.rebuild_scope_policy import bound_scope_instructions, rebuild_scope_instructions
from app.rebuild_text_delivery import rebuild_text_delivery
from app.source_function_inventory import inventory_digest
from app.source_text_options import source_text_options
from app.source_text_references import source_text_sections
from app.test_cases.source_fixtures import source_page


class RebuildTextDeliveryCases(TestCase):
    def fixture(self):
        paragraphs = "".join(f"<p>Originalabsatz {index}: {'Vollständiger Inhalt ' * 6}</p>" for index in range(80))
        document = f'<html lang="de"><head><title>Rechtliches</title></head><body>{paragraphs}</body></html>'
        page = {**source_page(document), "document_sha256": inventory_digest(document)}
        source = {"source_url": page["url"], "pages": [page]}
        review = {"source": source, "original_audit": {"complete": True}}
        builder = OriginalCatalogue()
        builder.source_inventory(source)
        builder.source_page(page, 0)
        catalogue = {
            **builder.result(),
            "source_sha256": inventory_digest(source),
            "audit_sha256": inventory_digest(review["original_audit"]),
            "limitations": [],
        }
        return review, catalogue

    def test_actual_generation_sections_and_complete_original_ranges_reach_page_and_global_planning(self):
        review, catalogue = self.fixture()
        for policy in [None, 1, 2]:
            previous = {**review, "text_section_policy": policy}
            self.assertEqual(rebuild_text_delivery(previous, review["source"], 0), [])
            self.assertNotIn("text_delivery", RebuildContexts(previous, catalogue).page(0))
        current = {**review, "text_section_policy": 3}
        contexts = RebuildContexts(current, catalogue)
        page = contexts.source["pages"][0]
        expected = source_text_sections(page, 0, **source_text_options(current, page))
        self.assertGreater(len(expected), 1)
        for index in [0, None]:
            context = contexts.page(index)
            delivery = context["text_delivery"][0]
            self.assertEqual(delivery["sections"], expected)
            self.assertEqual((delivery["maximum_file_lines"], delivery["maximum_line_characters"]), (150, 150))
            self.assertEqual((delivery["content_lines"], delivery["layout_lines"]), (60, 90))
            self.assertEqual([entry["index"] for entry in delivery["ordered_positions"]], list(range(len(page["text"]))))
            self.assertEqual(len(delivery["position_coverage"]), len(page["text"]))
            self.assertEqual([position for part in expected for position in range(part["start"], part["end"])], list(range(len(page["text"]))))
            self.assertEqual(compact_rebuild_context(context)["text_delivery"], context["text_delivery"])
            self.assertIn("sämtliche langen Texte", bound_scope_instructions(context))

    def test_delivery_changes_invalidate_context_and_exported_download_budget_and_catalogue_contract_remain_distinct(self):
        review, catalogue = self.fixture()
        current = {**review, "text_section_policy": 3}
        previous = RebuildContexts(review, catalogue).page(0)
        page = current["source"]["pages"][0]
        ordinary = RebuildContexts(current, catalogue).page(0)
        self.assertNotEqual(inventory_digest(previous), inventory_digest(ordinary))
        exported = {**current, "source_downloads": [{"kind": "HTML_PAGE", "url": page["url"]}]}
        context = RebuildContexts(exported, catalogue).page(0)
        self.assertEqual(context["text_delivery"][0]["content_lines"], 90)
        self.assertNotEqual(inventory_digest(context), inventory_digest(ordinary))
        self.assertEqual(context["scope_policy_sha256"], inventory_digest(rebuild_scope_instructions(context)))
        catalogued = {**current, "catalog_bindings": [{"source_page": 0, "page": "index.html"}]}
        self.assertEqual(rebuild_text_delivery(catalogued, review["source"], 0), [])

    def test_short_numbered_chapter_labels_stay_with_their_following_text_without_losing_or_reordering_blocks(self):
        labels = ["5. Erfassung von Daten", "g) Recht auf Widerspruch", "ж) Дополнительные сведения"]
        for label in labels:
            page = {"text": ["Vorheriger ausführlicher Absatz " * 18, label, "Vollständiger folgender Inhalt " * 18]}
            options = {"paragraph_markup": True, "compact_wrappers": True, "maximum_text_lines": 12, "keep_numbered_labels": True}
            sections = source_text_sections(page, 0, **options)
            self.assertEqual([(section["start"], section["end"]) for section in sections], [(0, 1), (1, 3)])
            self.assertTrue(all(section["expanded_lines"] <= 12 for section in sections))
            legacy = source_text_sections(page, 0, paragraph_markup=True, compact_wrappers=True, maximum_text_lines=12)
            self.assertEqual(legacy[0]["end"], 2)
            self.assertEqual([index for section in sections for index in range(section["start"], section["end"])], [0, 1, 2])
        page = {"text": ["1. Kapitel", "a) Unterkapitel", "Vollständiger Inhalt " * 12]}
        self.assertEqual(len(source_text_sections(page, 0, maximum_text_lines=12, keep_numbered_labels=True)), 1)

    def test_colon_introduction_and_short_unpunctuated_list_stay_together_inside_the_existing_budget(self):
        values = ["Vorheriger Absatz.", "1. Auskunft", "Die Auskunft umfasst:", "Verarbeitungszwecke", "Datenkategorien", "Nächster Absatz."]
        page = {"text": values}
        options = {"compact_wrappers": True, "maximum_text_lines": 4, "keep_numbered_labels": True, "text_groups": [[1, 5]]}
        sections = source_text_sections(page, 0, **options)
        self.assertEqual([(entry["start"], entry["end"]) for entry in sections], [(0, 1), (1, 5), (5, 6)])
        self.assertTrue(all(entry["expanded_lines"] <= 4 for entry in sections))
        oversized = {**options, "maximum_text_lines": 3}
        self.assertTrue(all(entry["expanded_lines"] <= 3 for entry in source_text_sections(page, 0, **oversized)))
        legacy = source_text_sections(page, 0, compact_wrappers=True, maximum_text_lines=4)
        self.assertEqual(legacy[0]["end"], 4)
