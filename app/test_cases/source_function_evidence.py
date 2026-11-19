from unittest import TestCase
from unittest.mock import patch

from app.source_function_evidence import source_function_evidence
from app.source_function_plan import page_function_plan

contao_template = """
new Request({
  url:'system/html/cron.txt',
  onComplete: function(txt) {
    if (!txt) txt = 0;
    if (parseInt(txt) < (Math.round(+new Date()/1000) - 300)) {
      new Request({url:'cron.php'}).get();
    }
  }
}).get();
"""


def script_page(text=contao_template, kind="SCRIPT"):
    return {"path": "index.html", "capabilities": [{"id": "p0:script0", "kind": kind, "source": {"url": None, "text": text}}]}


class SourceFunctionEvidenceCases(TestCase):
    def test_exact_vendor_template_identifies_only_the_browser_trigger_and_keeps_server_tasks_unknown(self):
        evidence = source_function_evidence(script_page())
        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0]["capability_id"], "p0:script0")
        self.assertEqual(evidence[0]["configured_server_jobs"], "UNKNOWN")
        self.assertEqual(evidence[0]["installed_cms_version"], "UNKNOWN")
        self.assertTrue(evidence[0]["template_reference"].endswith("/system/modules/frontend/templates/fe_page.html5"))
        self.assertTrue(evidence[0]["controller_reference"].endswith("/cron.php"))
        self.assertNotIn("PASSED", str(evidence))

    def test_changed_templates_custom_requests_missing_code_and_non_script_controls_get_no_vendor_attestation(self):
        for text in [None, "", contao_template.replace("cron.php", "custom.php"), contao_template + "fetch('/send-order');"]:
            with self.subTest(text=text):
                self.assertEqual(source_function_evidence(script_page(text)), [])
        self.assertEqual(source_function_evidence(script_page(kind="CONTROL")), [])

    def test_independent_planner_receives_the_exact_manufacturer_evidence_instead_of_a_forced_success(self):
        page = script_page()
        candidate = {
            "capabilities": [{"id": "p0:script0", "status": "UNSUPPORTED", "reason": "Serveraufgaben weiterhin unbekannt", "case_ids": []}],
            "cases": [],
        }
        with patch("app.source_function_plan.assess_source_functions", return_value=candidate) as model:
            self.assertEqual(page_function_plan(page, {}, []), candidate)
        self.assertEqual(model.call_args.args[0]["manufacturer_evidence"], source_function_evidence(page))
