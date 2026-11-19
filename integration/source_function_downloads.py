import os
from copy import deepcopy
from datetime import UTC, datetime, timedelta

from app.database import database
from app.function_result_protocol import validate_function_results
from app.models import WebsiteBuild
from app.source_function_receipt import source_function_receipt
from app.test_cases.function_download_fixtures import original_download_fixture, original_download_results
from integration.fixtures import approved_customer
from integration.support import IntegrationCase


class SourceDownloadReceiptCases(IntegrationCase):
    def test_actual_receipt_attests_both_download_files_before_returning_bound_results_and_rejects_modified_bytes(self):
        review, inventory, plan, contract, content = original_download_fixture()
        customer = approved_customer(1)
        build = database.session.query(WebsiteBuild).filter_by(customer_id=customer.id).one()
        build.review = review
        database.session.commit()
        before = build.status
        requests, responses = self.directory / "requests", self.directory / "responses"
        requests.mkdir(mode=0o700)
        responses.mkdir(mode=0o700)
        self.application.config.update(MOCK_BROWSER_REQUESTS=str(requests), MOCK_BROWSER_RESPONSES=str(responses), MOCK_BROWSER_UID=os.geteuid())
        current = {"id": "a" * 32, "expires_at": (datetime.now(UTC) + timedelta(minutes=15)).isoformat()}
        results = original_download_results(inventory, plan, contract, current["id"])
        for view in results["views"]:
            path = responses / view["downloads"][0]["file"]
            path.write_bytes(content)
            path.chmod(0o640)
        proof = {
            **results,
            "id": current["id"],
            "build_id": build.id,
            "page_index": 0,
            "checked_at": datetime.now(UTC).isoformat(),
            "status": "PASSED",
            "error": None,
        }
        result = source_function_receipt(deepcopy(proof), current, build.id, plan, inventory, inventory["pages"][0])
        self.assertEqual(validate_function_results(result, plan, inventory, inventory["pages"][0], downloads=[contract])["status"], "PASSED")
        self.assertTrue(all(view["downloads"][0]["comparison"]["status"] == "PASSED" for view in result["views"]))
        self.assertEqual(database.session.get(WebsiteBuild, build.id).status, before)
        path = responses / proof["views"][1]["downloads"][0]["file"]
        path.write_bytes(b"x" * len(content))
        with self.assertRaisesRegex(ValueError, "verändert"):
            source_function_receipt(deepcopy(proof), current, build.id, plan, inventory, inventory["pages"][0])
