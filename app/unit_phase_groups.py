from app.test_cases.browser_video_proof import BrowserVideoProofCases
from app.test_cases.domain_browser_failure import DomainBrowserFailureCases
from app.test_cases.e2e_readiness import E2EReadinessCases
from app.test_cases.form_feedback import FormRepairCases
from app.test_cases.generation_batch_repairs import GenerationBatchRepairCases
from app.test_cases.generation_batches import GenerationBatchCases
from app.test_cases.generation_css import GenerationCssCases
from app.test_cases.generation_grouping import GenerationGroupingCases
from app.test_cases.generation_media_preflight import GenerationMediaPreflightCases
from app.test_cases.generation_output_limits import GenerationOutputLimitCases
from app.test_cases.generation_validation_scope import GenerationValidationScopeCases
from app.test_cases.mock_step_evidence import MockStepEvidenceCases
from app.test_cases.mock_step_plan import MockStepPlanCases
from app.test_cases.mock_step_queued import MockStepQueueCases
from app.test_cases.mock_step_records import MockStepRecordCases
from app.test_cases.mock_step_values import MockStepValueCases
from app.test_cases.repair_context import RepairContextCases
from app.test_cases.repair_media import RepairMediaCases
from app.test_cases.website_first_publication import WebsiteFirstPublicationCases
from app.test_cases.website_source import WebsiteSourceCases
from app.test_cases.website_storage import WebsiteStorageCases

phase_groups = [
    (
        "generation",
        "Vollständige Erstellung großer Kundenwebsites",
        [
            GenerationBatchCases,
            GenerationBatchRepairCases,
            GenerationCssCases,
            GenerationGroupingCases,
            GenerationMediaPreflightCases,
            GenerationOutputLimitCases,
            GenerationValidationScopeCases,
            RepairContextCases,
            RepairMediaCases,
        ],
    ),
    ("source-repair", "Formularübernahme und konkrete Reparaturhinweise", [FormRepairCases]),
    (
        "website-phases",
        "Website-Testphasen und tatsächliche Messzeiten",
        [
            MockStepEvidenceCases,
            MockStepRecordCases,
            MockStepValueCases,
            MockStepPlanCases,
            MockStepQueueCases,
            DomainBrowserFailureCases,
            BrowserVideoProofCases,
        ],
    ),
    ("e2e-readiness", "Startvoraussetzungen für echte Website-Tests", [E2EReadinessCases]),
    ("website-shared", "Gemeinsame Website-Build- und Speicherregeln", [WebsiteSourceCases, WebsiteStorageCases, WebsiteFirstPublicationCases]),
]
