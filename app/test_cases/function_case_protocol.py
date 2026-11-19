from copy import deepcopy
from unittest import TestCase

from app.function_case_protocol import validate_function_case, validate_function_plan


def function_case(path="index.html"):
    return {
        "id": "calculate",
        "path": path,
        "description": "Originalberechnung mit echtem Zustandswechsel prüfen",
        "steps": [
            {"kind": "text", "selector": "#total", "value": "0", "attribute": ""},
            {"kind": "click", "selector": "#calculate", "value": "", "attribute": ""},
            {"kind": "text", "selector": "#total", "value": "3", "attribute": ""},
        ],
    }


class FunctionCaseProtocolCases(TestCase):
    def test_gestures_and_numeric_assertions_are_bounded_and_require_real_movement_and_ordered_finite_limits(self):
        for kind, values in [
            ("drag", ["40,50,70,50", "0,50,70,50", "40,50,40,50", "NaN,50,70,50", "40,50,700,50", "40,50,70"]),
            ("wheel", ["-300", "0", "601", "-601", "10.5", "1e2"]),
            ("range", ["-180,180", "180,-180", "NaN,180", "0,Infinity", "0,1000000000", "0,1,2"]),
            ("resize", ["844,390", "319,390", "844,1441", "844.5,390", "844,Infinity", "9999,390"]),
            ("size", ["1,390,200,900", "390,1,200,900", "1,390,900,200", "0,390,200,900", "1,9999,200,900", "1,390,200"]),
            ("frame", ["pages/page-7.html", "https://foreign.example/page.html", "../page.html", "/page.html", "page.html?x=1", "empty//page.html"]),
        ]:
            for position, value in enumerate(values):
                case = function_case()
                if kind in {"range", "size", "frame"}:
                    case["steps"][2].update(kind=kind, value=value, attribute="data-camera-yaw" if kind == "range" else "")
                else:
                    case["steps"][1].update(kind=kind, value=value, selector="" if kind == "resize" else "#calculate")
                with self.subTest(kind=kind, value=value):
                    if position == 0:
                        self.assertEqual(validate_function_case(case, {"index.html"}), case)
                    else:
                        with self.assertRaises(ValueError):
                            validate_function_case(case, {"index.html"})

    def setUp(self):
        self.inventory = {"pages": [{"path": "index.html", "capabilities": [{"id": "p0:control1", "kind": "CONTROL"}]}]}
        self.plan = {
            "capabilities": [{"id": "p0:control1", "status": "CASES_REQUIRED", "reason": "Originalberechnung erhalten", "case_ids": ["calculate"]}],
            "cases": [function_case()],
        }

    def test_function_plan_requires_exact_original_capability_coverage_and_owned_executable_cases(self):
        original = deepcopy(self.plan)
        self.assertEqual(validate_function_plan(self.plan, self.inventory), original)
        duplicated = {**deepcopy(original), "cases": [function_case(), function_case()]}
        with self.assertRaisesRegex(ValueError, "doppelte Kennungen: calculate"):
            validate_function_plan(duplicated, self.inventory)
        unresolved = deepcopy(original)
        unresolved["capabilities"][0]["case_ids"] = ["p8:tour"]
        with self.assertRaisesRegex(ValueError, r"p8:tour.*vorhandene Fall-ids \[calculate\]"):
            validate_function_plan(unresolved, self.inventory)
        for change in ["missing", "duplicate", "foreign", "missing_case", "unreferenced", "wrong_page"]:
            plan = deepcopy(original)
            with self.subTest(change=change):
                if change == "missing":
                    plan["capabilities"] = []
                elif change == "duplicate":
                    plan["capabilities"].append(deepcopy(plan["capabilities"][0]))
                elif change == "foreign":
                    plan["capabilities"][0]["id"] = "p0:foreign0"
                elif change == "missing_case":
                    plan["cases"] = []
                elif change == "unreferenced":
                    plan["cases"].append({**function_case(), "id": "foreign"})
                else:
                    plan["cases"][0]["path"] = "pages/page-2.html"
                with self.assertRaises(ValueError):
                    validate_function_plan(plan, self.inventory)
        self.assertEqual(self.plan, original)

    def test_forms_and_controls_cannot_be_suppressed_as_libraries_and_unsupported_never_becomes_success(self):
        for kind in ["FORM", "CONTROL", "SCRIPT"]:
            self.inventory["pages"][0]["capabilities"][0]["kind"] = kind
            self.inventory["pages"][0]["capabilities"][0]["source"] = {"text": "Own known script"}
            plan = {"capabilities": [{"id": "p0:control1", "status": "SUPPORT_ONLY", "reason": "Bibliothek", "case_ids": []}], "cases": []}
            with self.subTest(kind=kind):
                if kind == "SCRIPT":
                    self.assertEqual(validate_function_plan(plan, self.inventory), plan)
                else:
                    with self.assertRaises(ValueError):
                        validate_function_plan(plan, self.inventory)
            plan["capabilities"][0]["status"] = "UNSUPPORTED"
            self.assertEqual(validate_function_plan(plan, self.inventory)["capabilities"][0]["status"], "UNSUPPORTED")

    def test_function_cases_need_observed_before_and_after_states_and_reject_dynamic_code_or_unbounded_actions(self):
        for change in ["no_before", "no_after", "no_action", "dynamic", "shortcut", "negative_count", "foreign_attribute", "selector_chain"]:
            case = function_case()
            with self.subTest(change=change):
                if change == "no_before":
                    case["steps"][0]["kind"] = "click"
                elif change == "no_after":
                    case["steps"][2]["kind"] = "click"
                elif change == "no_action":
                    case["steps"][1].update(kind="visible", value="")
                elif change == "dynamic":
                    case["steps"][1]["kind"] = "evaluate"
                elif change == "shortcut":
                    case["steps"][1].update(kind="press", value="Control+L")
                elif change == "negative_count":
                    case["steps"][2].update(kind="count", value="-1")
                elif change == "selector_chain":
                    case["steps"][1]["selector"] = "#own >> text=foreign"
                else:
                    case["steps"][2]["attribute"] = "onclick"
                with self.assertRaises(ValueError):
                    validate_function_case(case, {"index.html"})
