from copy import deepcopy
from tempfile import TemporaryDirectory
from unittest import TestCase

from app.agent_workspace import AgentWorkspace
from app.function_case_protocol import validate_function_plan
from app.function_map_contract import function_map_contract
from app.function_map_protocol import requested_function_maps
from app.source_function_inventory import source_function_inventory
from app.source_generation_hints import generation_text_hints
from app.source_link_cleanup import normalize_source_links
from app.source_maps import location_urls, map_frame_url, original_maps
from app.source_preservation import check_source_preservation
from app.test_cases.source_fixtures import source_page
from app.website_validation import SiteValidationError


def original_map_fixture():
    script = (
        "const settings={center:new google.maps.LatLng(51.19237,6.44233)};"
        'const view=new google.maps.Map(document.getElementById("map"),settings);'
        "const marker=new google.maps.Marker({position:new google.maps.LatLng(51.19237,6.44233),map:view});"
    )
    page = source_page(
        '<p>Original address</p><div id="map"></div><script src="http://maps.google.com/maps/api/js"></script><script>' + script + "</script>"
    )
    source = {"source_url": page["url"], "pages": [page]}
    inventory = source_function_inventory(source)
    own = inventory["pages"][0]
    entry = own["maps"][0]
    case = {
        "id": "original-map",
        "path": "index.html",
        "description": "Originalstandort erst nach Zustimmung mit Routenlink laden",
        "steps": [
            {"kind": "count", "selector": "iframe", "value": "0", "attribute": ""},
            {"kind": "click", "selector": "button", "value": "", "attribute": ""},
            {"kind": "frame", "selector": "iframe", "value": entry["frame_url"], "attribute": ""},
        ],
    }
    plan = {
        "cases": [case],
        "capabilities": [
            {"id": capability["id"], "status": "CASES_REQUIRED", "reason": "Standort erhalten", "case_ids": [case["id"]]}
            for capability in own["capabilities"]
        ],
    }
    return source, own, plan


class SourceMapCases(TestCase):
    def test_maps_derive_only_one_matching_original_center_and_marker_without_claiming_runtime_success(self):
        source, page, plan = original_map_fixture()
        original = deepcopy(source)
        record = original_maps(source["pages"][0])[0]
        contract = function_map_contract(page)["map_test_contract"]
        self.assertTrue(contract["exactly_one_frame_step_per_map_across_all_cases"])
        self.assertEqual(contract["maps"][0]["capability_ids"], [page["maps"][0]["id"], page["maps"][0]["dependency_id"]])
        self.assertEqual(contract["maps"][0]["frame_step"]["value"], page["maps"][0]["frame_url"])
        self.assertEqual(function_map_contract({}), {})
        self.assertEqual((record["latitude"], record["longitude"]), (51.19237, 6.44233))
        self.assertEqual(record["original_runtime"], "UNVERIFIED_CONFIGURATION_ONLY")
        self.assertEqual(validate_function_plan(plan, {"pages": [page]}), plan)
        self.assertEqual(source, original)
        for change in ["marker", "node", "duplicates", "working_dependency"]:
            changed = deepcopy(source["pages"][0])
            if change == "marker":
                changed["scripts"][1]["text"] = changed["scripts"][1]["text"].replace(
                    "position:new google.maps.LatLng(51.19237", "position:new google.maps.LatLng(52"
                )
            elif change == "node":
                changed["interactive_elements"] = []
            elif change == "duplicates":
                changed["interactive_elements"] *= 2
            else:
                changed["scripts"][0]["url"] = "https://maps.google.com/maps/api/js"
            self.assertEqual(original_maps(changed), [])

    def test_map_frames_reject_foreign_points_credentials_queries_and_missing_or_duplicate_execution(self):
        source, page, plan = original_map_fixture()
        frame = page["maps"][0]["frame_url"]
        self.assertTrue(map_frame_url(frame))
        for value in [frame + "&marker=1,2", frame.replace("www.openstreetmap.org", "user@www.openstreetmap.org"), frame + "#map"]:
            self.assertFalse(map_frame_url(value))
        for change in ["point", "missing", "duplicate", "support"]:
            changed = deepcopy(plan)
            if change == "point":
                changed["cases"][0]["steps"][-1]["value"] = location_urls(52, 7)["frame_url"]
            elif change == "missing":
                changed["cases"][0]["steps"][-1] = {"kind": "visible", "selector": "iframe", "value": "", "attribute": ""}
            elif change == "duplicate":
                changed["cases"][0]["steps"].append(deepcopy(changed["cases"][0]["steps"][-1]))
            else:
                changed["capabilities"][-1].update(status="SUPPORT_ONLY", case_ids=[])
            with self.subTest(change=change), self.assertRaises(ValueError) as failure:
                validate_function_plan(changed, {"pages": [page]})
            if change == "point":
                self.assertIn(frame, str(failure.exception))
                self.assertIn(plan["cases"][0]["id"], str(failure.exception))
            elif change == "duplicate":
                self.assertIn("mehr als einen frame-Schritt", str(failure.exception))
        self.assertEqual(requested_function_maps(plan, page)[0]["route_url"], page["maps"][0]["route_url"])
        self.assertEqual(source["pages"][0]["text"], ["Original address"])

    def test_map_route_survives_cleanup_only_for_original_point_and_unrelated_links_stay_blocked(self):
        source, page, plan = original_map_fixture()
        address = page["maps"][0]["route_url"]
        with TemporaryDirectory() as directory:
            workspace = AgentWorkspace(directory, "map-source")
            html = "\n".join(
                [
                    '<html lang="de"><head><meta name="viewport" content="width=device-width"></head><body>',
                    "<p>Original address</p>",
                    '<a href="' + address.replace("&", "&amp;") + '">Route</a>',
                    "</body></html>",
                ]
            )
            workspace.apply({"files": [{"path": "index.html", "content": html}], "delete": []})
            self.assertEqual(normalize_source_links(workspace, source)["removed_unapproved_links"], 0)
            self.assertEqual(check_source_preservation(workspace, source)["original_links"], "PASSED")
            wrong = html.replace(address.replace("&", "&amp;"), location_urls(52, 7)["route_url"].replace("&", "&amp;"))
            workspace.apply({"files": [{"path": "index.html", "content": wrong}], "delete": []})
            with self.assertRaises(SiteValidationError):
                check_source_preservation(workspace, source)
            self.assertEqual(normalize_source_links(workspace, source)["removed_unapproved_links"], 1)
        hints = generation_text_hints({}, source["pages"][0], 0)
        self.assertEqual(hints["map_replacements"][0]["route_url"], address)
