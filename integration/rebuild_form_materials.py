from app.rebuild_form_materials import planning_form_materials, scope_form_materials
from app.website_form_response import messages
from integration.website_form_fixtures import WebsiteFormCase


class RebuildFormMaterialCases(WebsiteFormCase):
    def test_plan_exposes_the_public_submission_flow_only_for_its_approved_form(self):
        page = self.original["pages"][0]
        review = {"source": self.original, "form_backend_id": self.build.id}
        materials = planning_form_materials(review)
        selected = materials.copy()
        scope_form_materials(selected, page, 0)
        contract = selected["preview_form_service"]["forms"][0]
        self.assertNotIn("preview_form_contracts", selected)
        self.assertNotIn(self.backend.preview_recipient, str(selected))
        self.assertEqual(contract["fields"], page["forms"][0]["fields"])
        self.assertEqual(contract["action"], self.path)
        self.assertEqual(contract["language"], "en")
        self.assertEqual(contract["challenge_image"], self.path + "/challenge.png")
        self.assertEqual(contract["challenge_field"], "f_sicherheitscode")
        self.challenge()
        response = self.submit()
        self.assertEqual(response.status_code, 303)
        receipt_prefix = contract["receipt_after_303"].removesuffix("{nonce}")
        self.assertTrue(response.location.startswith(receipt_prefix))
        receipt = self.client.get(response.location, base_url=self.base)
        self.assertIn(contract["receipt_text"], receipt.get_data(as_text=True))
        self.assertEqual(contract["invalid_text"], messages["en"][2])
        other = materials.copy()
        scope_form_materials(other, {"forms": []}, 1)
        self.assertEqual(other, {"form_backend": None})
        self.assertEqual(planning_form_materials({"source": self.original}), {"form_backend": None})
