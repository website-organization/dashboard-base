from app.test_cases.mock_step_evidence import MockStepEvidenceCases
from app.test_cases.mock_step_plan import MockStepPlanCases
from app.test_cases.mock_step_records import MockStepRecordCases
from app.test_cases.mock_step_values import MockStepValueCases

phase_groups = [
    (
        "website-phases",
        "Website-Testphasen und tatsächliche Messzeiten",
        [MockStepEvidenceCases, MockStepRecordCases, MockStepValueCases, MockStepPlanCases],
    )
]
