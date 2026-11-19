from copy import deepcopy
from unittest import TestCase

from app.function_case_protocol import validate_function_plan
from app.function_result_protocol import validate_function_results
from app.source_function_downloads import source_function_downloads
from app.test_cases.function_download_fixtures import original_download_fixture, original_download_results


class FunctionDownloadCases(TestCase):
    def test_original_download_requires_native_file_action_in_its_own_case_instead_of_an_attribute_or_plain_click(self):
        _, inventory, plan, _, _ = original_download_fixture()
        self.assertEqual(validate_function_plan(plan, inventory), plan)
        for change in ["click", "attribute", "foreign", "duplicate", "wrong_case"]:
            candidate = deepcopy(plan)
            action = candidate["cases"][0]["steps"][1]
            if change in {"click", "attribute"}:
                action.update(
                    kind=change, value="" if change == "click" else "assets/original.pdf", attribute="href" if change == "attribute" else ""
                )
            elif change == "foreign":
                action["value"] = "p0:control999"
            elif change == "duplicate":
                candidate["cases"][0]["steps"].insert(2, dict(action))
            else:
                candidate["cases"].append({**deepcopy(candidate["cases"][0]), "id": "other-download"})
                candidate["cases"][0]["steps"][1].update(kind="click", value="")
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_function_plan(candidate, inventory)

    def test_download_contract_binds_current_source_original_bytes_safe_filename_and_own_media_path(self):
        review, inventory, plan, contract, _ = original_download_fixture()
        original = deepcopy(review)
        self.assertEqual(source_function_downloads(review, plan, inventory["pages"][0]), [contract])
        for key, value in [
            ("kind", "HTML_PAGE"),
            ("source_sha256", "f" * 64),
            ("sha256", "bad"),
            ("bytes", True),
            ("bytes", 20 * 1024 * 1024 + 1),
            ("path", "../foreign.pdf"),
            ("path", "index.html"),
            ("filename", None),
            ("filename", "folder/original.pdf"),
            ("recovery", {}),
        ]:
            candidate = deepcopy(review)
            candidate["source_downloads"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                source_function_downloads(candidate, plan, inventory["pages"][0])
        for change in ["stale", "duplicate", "missing"]:
            candidate = deepcopy(review)
            if change == "stale":
                candidate["source_downloads_source_sha256"] = "f" * 64
            elif change == "duplicate":
                candidate["source_downloads"] *= 2
            else:
                candidate["source_downloads"] = []
            with self.subTest(change=change), self.assertRaises(ValueError):
                source_function_downloads(candidate, plan, inventory["pages"][0])
        self.assertEqual(review, original)

    def test_successful_case_alone_cannot_replace_complete_attested_desktop_and_mobile_download_files(self):
        _, inventory, plan, contract, _ = original_download_fixture()
        proof = original_download_results(inventory, plan, contract, "a" * 32, attested=True)
        self.assertEqual(validate_function_results(proof, plan, inventory, inventory["pages"][0], downloads=[contract])["status"], "PASSED")
        for change in ["missing", "duplicate", "filename", "sha256", "bytes", "contract_sha256", "comparison", "foreign"]:
            candidate = deepcopy(proof)
            selected = candidate["views"][0]
            download = selected["downloads"][0]
            if change == "missing":
                selected["downloads"] = []
            elif change == "duplicate":
                selected["downloads"].append(dict(download))
            elif change == "comparison":
                download.pop("comparison")
            elif change == "foreign":
                download["id"] = "p0:control999"
            else:
                download[change] = True if change == "bytes" else "Wrong original value"
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_function_results(candidate, plan, inventory, inventory["pages"][0], downloads=[contract])
