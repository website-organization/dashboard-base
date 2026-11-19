from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase

from app.function_plan_schema import function_plan_schema
from app.function_result_protocol import function_view_checks
from app.source_function_inventory import inventory_digest, source_function_inventory
from app.source_function_plan import function_instructions
from app.source_function_review import source_function_review_error, validate_source_function_review
from app.source_information_scope import source_information_scope
from app.test_cases.function_case_protocol import function_case
from app.test_cases.source_fixtures import source_page


def own_function_review():
    page = {**source_page('<button id="calculate">Berechnen</button><output id="total">0</output>'), "aliases": []}
    source = {"source_url": page["url"], "pages": [page]}
    inventory = source_function_inventory(source)
    plan = {
        "capabilities": [
            {"id": entry["id"], "status": "CASES_REQUIRED", "reason": "Originalberechnung", "case_ids": ["calculate"]}
            for entry in inventory["pages"][0]["capabilities"]
        ],
        "cases": [function_case()],
    }
    identity = {
        "source_sha256": inventory["source_sha256"],
        "website_sha256": "a" * 64,
        "planner_sha256": inventory_digest({"instructions": function_instructions, "schema": function_plan_schema()}),
    }
    result = {"id": "calculate", "status": "PASSED", "completed_steps": 3, "failed_step": None, "error": None, "duration_ms": 100}
    proof = {
        "source_sha256": inventory["source_sha256"],
        "plan_sha256": inventory_digest(plan),
        "views": [{"width": width, "cases": [deepcopy(result)], "checks": dict(function_view_checks)} for width in [1440, 390]],
    }
    publication = {"commit": "b" * 40, "sequence": 4, "source_tree": "c" * 40}
    checked = {"policy": 1, "status": "PASSED", "build_id": 1, **publication, **identity, "pages": {"0": proof}}
    review = {
        "source_function_policy": 1,
        "source": source,
        "source_tree": publication["source_tree"],
        "response": {"files": [{"path": "index.html", "content": '<button id="calculate">Berechnen</button><output id="total">0</output>'}]},
        "source_functions": checked,
        "function_planning": {"policy": 1, "complete": True, **identity, "pages": {"0": plan}},
    }
    return review, publication


class SourceFunctionReviewCases(TestCase):
    def test_visible_original_information_is_checked_only_on_its_reachable_sections(self):
        review, _ = own_function_review()
        review["source"]["pages"][0]["text"] = ["Original information"]
        review["response"]["files"] = [
            {"path": "index.html", "content": '<a href="index-part-1.html">Weiter</a>'},
            {"path": "index-part-1.html", "content": '<p>Original information</p><a href="index-abschnitt-2.html">Weiter</a>'},
            {"path": "index-abschnitt-2.html", "content": '<a href="index.html">Zurück</a>'},
            {"path": "index-part-3.html", "content": "Unreachable information"},
            {"path": "contact.html", "content": "Foreign original information"},
        ]
        expected = {"paths": ["index.html", "index-part-1.html", "index-abschnitt-2.html"], "texts": ["Original information"], "media": []}
        self.assertEqual(source_information_scope(review, {"path": "index.html", "source_page": 0}), expected)
        review["response"]["files"].pop(0)
        with self.assertRaises(ValueError):
            source_information_scope(review, {"path": "index.html", "source_page": 0})

    def test_complete_function_review_is_bound_to_original_planner_build_and_publication_without_mutating_evidence(self):
        review, publication = own_function_review()
        original = deepcopy(review)
        self.assertEqual(
            validate_source_function_review(review, review["source_functions"], 1, publication), {"status": "PASSED", "pages": 1, "executed_cases": 2}
        )
        self.assertIn("Nachbauplan fehlt", source_function_review_error(SimpleNamespace(id=1, review=review, update_request_id=None), publication))
        self.assertEqual(review, original)

    def test_missing_stale_foreign_or_unexecuted_function_proofs_cannot_unlock_admin_review(self):
        for change in [
            "missing",
            "policy",
            "build_id",
            "commit",
            "sequence",
            "source_tree",
            "source_sha256",
            "website_sha256",
            "planner_sha256",
            "page",
            "mobile",
            "steps",
            "planning",
            "legacy_source",
        ]:
            review, publication = own_function_review()
            proof = review["source_functions"]
            if change == "missing":
                review.pop("source_functions")
            elif change in {"policy", "build_id", "sequence"}:
                proof[change] = True if change == "policy" else 9
            elif change in {"commit", "source_tree", "source_sha256", "website_sha256", "planner_sha256"}:
                proof[change] = "f" * len(proof[change])
            elif change == "page":
                proof["pages"].pop("0")
            elif change == "mobile":
                proof["pages"]["0"]["views"].pop()
            elif change == "steps":
                proof["pages"]["0"]["views"][1]["cases"][0]["completed_steps"] = 2
            elif change == "planning":
                review["function_planning"]["complete"] = False
            else:
                review["source"]["pages"][0].pop("behavior_version")
            with self.subTest(change=change):
                build = SimpleNamespace(id=1, review=review, update_request_id=None)
                self.assertIsNotNone(source_function_review_error(build, publication))

    def test_changed_original_information_and_unresolved_capabilities_invalidate_otherwise_successful_browser_results(self):
        review, publication = own_function_review()
        review["source"]["pages"][0]["text"].append("Neue ursprüngliche Information")
        with self.assertRaises(ValueError):
            validate_source_function_review(review, review["source_functions"], 1, publication)
        review, publication = own_function_review()
        plan = review["function_planning"]["pages"]["0"]
        plan["capabilities"][0].update(status="UNSUPPORTED", case_ids=[])
        plan["cases"] = []
        proof = review["source_functions"]["pages"]["0"]
        proof["plan_sha256"] = inventory_digest(plan)
        for view in proof["views"]:
            view["cases"] = []
        with self.assertRaises(ValueError):
            validate_source_function_review(review, review["source_functions"], 1, publication)

    def test_unknown_review_policies_fail_closed_and_legacy_or_intentional_update_contracts_remain_explicit(self):
        review, publication = own_function_review()
        build = SimpleNamespace(id=1, review=review, update_request_id=None)
        for policy in [True, "1", 2, None]:
            review["source_function_policy"] = policy
            with self.subTest(policy=policy):
                self.assertIsNotNone(source_function_review_error(build, publication))
        review.pop("source_function_policy")
        self.assertIsNotNone(source_function_review_error(build, publication))
        self.assertIsNone(source_function_review_error(SimpleNamespace(id=1, review={}, update_request_id=None), publication))
        review["source_function_policy"] = 1
        build.update_request_id = 1
        review.pop("source_functions")
        self.assertIsNone(source_function_review_error(build, publication))
