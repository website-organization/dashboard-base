import hashlib
import time
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from app.probe_protocol import source_result
from app.source_function_inventory import source_function_inventory
from app.source_http import SourceUnavailable
from app.source_panorama import collect_panorama
from app.source_panorama_config import panorama_configuration
from app.source_panorama_references import panorama_address
from app.test_cases.source_fixtures import source_page

origin = "https://own-source.example.invalid/"


def panorama_xml(next_scene="", extras=""):
    faces = " ".join(f'tile{index}url="images/face-{index}.jpg"' for index in range(6))
    larger = " ".join(f'tile{index}url="images/large-{index}.jpg"' for index in range(6))
    hotspot = f'<hotspot pan="20" tilt="3" url="{next_scene}" title="Empfang" target=""/>' if next_scene else ""
    return (
        f'<panorama><input tilesize="300" {faces}/><altinput tilesize="800" {larger}/><view fovmode="0">'
        '<start pan="4.9" tilt="-0.5" fov="50.87"/><min pan="0" tilt="-70" fov="20"/>'
        '<max pan="360" tilt="70" fov="120"/></view><control lockedmouse="0"/><autorotate startloaded="0"/>'
        f'<hotspots>{hotspot}</hotspots><userdata title=""/>{extras}</panorama>'
    ).encode()


class SourcePanoramaCases(TestCase):
    def test_largest_declared_original_faces_camera_limits_and_scene_targets_are_preserved_without_guessing(self):
        content = panorama_xml("second.swf")
        result = panorama_configuration(origin + "start.xml", content)
        self.assertEqual(result["faces"], [origin + f"images/large-{index}.jpg" for index in range(6)])
        self.assertEqual(result["face_size"], 800)
        self.assertEqual(result["camera"]["start"], {"pan": 4.9, "tilt": -0.5, "fov": 50.87})
        self.assertEqual(result["fov_mode"], 0)
        self.assertEqual(result["hotspots"][0]["scene"], origin + "second.xml")
        self.assertEqual(result["sha256"], hashlib.sha256(content).hexdigest())
        self.assertEqual(result["unsupported_nodes"], [])
        self.assertEqual(len(result["inputs"]), 2)

    def test_malformed_geometry_missing_faces_foreign_images_and_unsafe_xml_fail_instead_of_approving_partial_content(self):
        valid = panorama_xml()
        invalid = [
            valid.replace(b'tile0url="images/face-0.jpg"', b""),
            valid.replace(b'fov="50.87"', b'fov="NaN"'),
            valid.replace(b'fovmode="0"', b'fovmode="1.5"'),
            valid.replace(b'tilt="-0.5"', b'tilt="80"'),
            valid.replace(b"images/large-0.jpg", b"https://foreign.example.invalid/face.jpg"),
            b'<!DOCTYPE panorama [<!ENTITY remote SYSTEM "file:///etc/passwd">]><panorama>&remote;</panorama>',
            b"<panorama>",
        ]
        for content in invalid:
            with self.subTest(content=content[:120]), self.assertRaises(SourceUnavailable):
                panorama_configuration(origin + "start.xml", content)
        unsupported = panorama_configuration(origin + "start.xml", panorama_xml(extras='<business-data url="unknown"/>'))
        self.assertEqual(unsupported["unsupported_nodes"], ["business-data"])

    def test_nested_original_tour_cycles_shared_scripts_contact_images_and_legacy_fallback_are_captured_completely(self):
        warning = "This content requires HTML5/CSS3, WebGL, or Adobe Flash Player Version 9 or higher."
        page = source_page(f"<p>{warning}</p>", origin)
        page["aliases"] = []
        page["scripts"] = [{"url": origin + "skin.js", "text": None}, {"text": 'new pano2vrPlayer("view").readConfigUrl("start.xml");'}]
        script = (
            'this.button.ggId="Icon-Empfang";me.player.openNext("second.swf","");'
            'this.map.ggId="Icon-Anfahrt";me.player.openUrl("https://maps.example.invalid/route","");'
            'this.card.ggId="Navi-Kontakt";image.src=basePath+"images/contact.png";'
            'this.icon.ggId="Icon-Empfang";image.src=basePath+"images/room-icon.png";'
        )
        configs = {origin + "start.xml": panorama_xml("second.swf"), origin + "second.xml": panorama_xml("start.swf")}
        cache = {}
        with patch("app.source_panorama.fetch_public", side_effect=lambda url, **_: (url, "text/xml", configs[url])) as fetch:
            collect_panorama(page, time.monotonic() + 20, {origin + "skin.js": {"text": script}}, cache)
            self.assertEqual(fetch.call_count, 2)
        self.assertEqual(len(page["panoramas"][0]["scenes"]), 2)
        self.assertEqual(page["text"], [])
        self.assertEqual(page["implementation_text"], [warning])
        self.assertEqual(
            page["links"],
            [
                {
                    "url": "https://maps.example.invalid/route",
                    "text": "Anfahrt",
                    "absolute": True,
                    "runtime": {"kind": "PANORAMA", "initial": origin + "start.xml"},
                }
            ],
        )
        self.assertEqual({entry["kind"] for entry in page["media"]}, {"panorama-face", "panorama-content", "panorama-ui"})
        source = {"source_url": origin, "pages": [page]}
        self.assertTrue(source_result(source))
        self.assertIn("PANORAMA", [entry["kind"] for entry in source_function_inventory(source)["pages"][0]["capabilities"]])
        incomplete = deepcopy(source)
        incomplete["pages"][0].pop("panoramas")
        self.assertFalse(source_result(incomplete))

    def test_panorama_addresses_reject_foreign_origins_credentials_invalid_ports_and_control_characters(self):
        for address in [
            "https://foreign.example.invalid/face.jpg",
            "https://user:password@own-source.example.invalid/face.jpg",
            "https://own-source.example.invalid:65536/face.jpg",
            "images/face\n.jpg",
            "data:text/html,invalid",
        ]:
            with self.subTest(address=address), self.assertRaises(SourceUnavailable):
                panorama_address(origin, address)
