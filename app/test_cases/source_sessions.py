import unittest
from copy import deepcopy

from app.source_preservation import SourceFunctionUnavailable, check_source_functions
from app.test_cases.source_fixtures import source_page


class SourceSessionCases(unittest.TestCase):
    def test_original_cms_captcha_requires_function_transfer_without_mutating_frozen_source(self):
        page = source_page(
            '<form action="/nextshopcms/show.asp?fkt=submit&amp;lang=de&amp;e1=9" method="post">'
            '<textarea name="nachricht">Own message</textarea><input name="f_sicherheitscode">'
            '<img src="/nextshopcms/cmsimagetext-zufall.asp" alt=""><button>Send</button></form>'
        )
        source = {"pages": [page]}
        original = deepcopy(source)
        self.assertFalse(page["forms"][0]["requires_session"])
        with self.assertRaises(SourceFunctionUnavailable):
            check_source_functions(source)
        self.assertEqual(source, original)

    def test_regular_images_unrelated_endpoints_and_other_origins_do_not_trigger_cms_session_detection(self):
        for action, image in [
            ("/send", "/nextshopcms/cmsimagetext-zufall.asp"),
            ("/nextshopcms/show.asp?fkt=search", "/nextshopcms/cmsimagetext-zufall.asp"),
            ("/nextshopcms/show.asp?fkt=submit", "/nextshopcms/cmsimage.asp?id=1"),
            ("/nextshopcms/show.asp?fkt=submit", "https://other.example.invalid/nextshopcms/cmsimagetext-zufall.asp"),
        ]:
            page = source_page('<form action="' + action + '"><input name="own"><img src="' + image + '" alt=""></form>')
            with self.subTest(action=action, image=image):
                self.assertIsNone(check_source_functions({"pages": [page]}))
        page = source_page('<img src="/nextshopcms/cmsimagetext-zufall.asp" alt="">')
        self.assertIsNone(check_source_functions({"pages": [page]}))
