from copy import deepcopy
from unittest import TestCase

from app.source_panorama_observations import refresh_panorama_observation_pages, validate_original_panorama_observation


def observation(width):
    inputs = (
        ["PINCH_START", "PINCH_SPREAD", "ONE_FINGER_REMAINS", "ONE_FINGER_HELD_AFTER_DELAY", "ALL_FINGERS_RELEASED"]
        if width == 390
        else ["DRAG_HELD", "DRAG_HELD_AFTER_DELAY", "DRAG_RELEASED"]
    )
    phases = ["LOADED", "AUTOROTATION", *inputs, "AUTOROTATION_RESTART", "KEYBOARD_BEFORE", "KEYBOARD_RIGHT", "WHEEL_BEFORE", "WHEEL_POSITIVE"]
    camera = {"pan": 1, "tilt": 0, "fov": 80}
    return {
        "policy": 1,
        "provider": "PANO2VR",
        "events": [{"phase": phase, "at": (index + 1) * 6000, "camera": camera.copy()} for index, phase in enumerate(phases)],
        "limits": [{"requested_fov": fov, "requested_tilt": tilt, "camera": camera.copy()} for fov in [1, 179] for tilt in [-89, 89]],
        "about": {"text": "Created with Pano2VR", "links": [{"text": "Pano2VR", "url": "http://pano2vr.com"}]},
    }


class OriginalPanoramaObservationCases(TestCase):
    def test_original_observations_require_complete_real_states_timings_geometry_and_bounded_provenance(self):
        for width in [1440, 390]:
            value = observation(width)
            self.assertEqual(validate_original_panorama_observation(value, width), value)
            for change in ["policy", "missing", "phase", "time", "wait", "camera", "limits", "about"]:
                modified = deepcopy(value)
                if change == "policy":
                    modified["policy"] = True
                elif change == "missing":
                    modified["events"].pop()
                elif change == "phase":
                    modified["events"][0]["phase"] = "PASSED"
                elif change == "time":
                    modified["events"][-1]["at"] = 1
                elif change == "wait":
                    index = next(index for index, event in enumerate(modified["events"]) if event["phase"].endswith("HELD_AFTER_DELAY"))
                    modified["events"][index]["at"] = modified["events"][index - 1]["at"] + 1
                elif change == "camera":
                    modified["limits"][0]["camera"]["fov"] = float("nan")
                elif change == "limits":
                    modified["limits"][0]["requested_fov"] = True
                else:
                    modified["about"]["links"][0]["url"] = "a" * 4097
                with self.subTest(width=width, change=change), self.assertRaises(ValueError):
                    validate_original_panorama_observation(modified, width)

    def test_new_observation_policy_only_invalidates_old_panorama_pages_and_keeps_other_completed_pages(self):
        source = {"pages": [{}, {"panoramas": ["original"]}, {"panoramas": ["current"]}]}
        state = {
            "pages": {"0": {"capture_id": "keep"}, "1": {}, "2": {"panorama_policy": 1}},
            "attempts": {"0": 1, "1": 2, "2": 1},
            "complete": True,
            "original_inventory_approved": False,
        }
        self.assertEqual(refresh_panorama_observation_pages(state, source), ["1"])
        self.assertEqual(set(state["pages"]), {"0", "2"})
        self.assertEqual(state["attempts"], {"0": 1, "2": 1})
        self.assertNotIn("complete", state)
        self.assertEqual(refresh_panorama_observation_pages(state, source), [])
