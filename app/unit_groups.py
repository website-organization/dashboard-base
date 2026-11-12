from app.test_cases.access_boundaries import AccessBoundaryCases
from app.test_cases.agent_boundaries import AgentBoundaryCases
from app.test_cases.bank_configuration import BankConfigurationCases
from app.test_cases.bank_statements_transport import BankStatementTransportCases
from app.test_cases.bank_transport import BankTransportCases
from app.test_cases.bank_values import BankValueCases
from app.test_cases.bank_xml import BankXmlCases
from app.test_cases.billing_validation import BillingValidationCases
from app.test_cases.controller_artifacts import ControllerArtifactCases
from app.test_cases.controller_capacity import ControllerCapacityCases
from app.test_cases.controller_metrics import ControllerMetricCases
from app.test_cases.controller_registry import ControllerRegistryCases
from app.test_cases.controller_routes import ControllerRouteCases
from app.test_cases.customer_orders import CustomerOrderCases
from app.test_cases.domain_dns import DomainDnsCases
from app.test_cases.domain_dns_values import DomainDnsFreshnessCases
from app.test_cases.domain_identity import DomainIdentityCases
from app.test_cases.domain_protocol import DomainProtocolCases
from app.test_cases.domain_receipts import DomainReceiptCases
from app.test_cases.e2e_versions import E2EVersionCases
from app.test_cases.frontend import FrontendCases
from app.test_cases.git_credentials import GitCredentialCases
from app.test_cases.gmail_client import GmailClientCases
from app.test_cases.gmail_configuration import GmailConfigurationCases
from app.test_cases.google_transport import GoogleTransportCases
from app.test_cases.health_process_transport import HealthProcessTransportCases
from app.test_cases.hosting_artifacts import HostingArtifactBoundaryCases
from app.test_cases.hosting_history import HostingHistoryCases
from app.test_cases.hosting_measurements import HostingMeasurementCases
from app.test_cases.hosting_resource_values import HostingResourceValueCases
from app.test_cases.hosting_rules import HostingRuleCases
from app.test_cases.hosting_sampler import HostingSamplerCases
from app.test_cases.incoming_mail import IncomingMailCases
from app.test_cases.invoice_proof import InvoiceProofCases
from app.test_cases.job_rules import JobRuleCases
from app.test_cases.lead_progress import LeadProgressCases
from app.test_cases.lead_progress_files import LeadProgressFileCases
from app.test_cases.lead_step_evidence import LeadStepEvidenceCases
from app.test_cases.mail_messages import MailMessageCases
from app.test_cases.mail_outbox import MailOutboxCases
from app.test_cases.mail_recovery_tokens import MailRecoveryTokenCases
from app.test_cases.measurement_filesystem import HostingMeasurementFilesystemCases
from app.test_cases.media_processes import MediaProcessCases
from app.test_cases.media_references import MediaReferenceCases
from app.test_cases.media_report_protocol import MediaReportProtocolCases
from app.test_cases.media_selection import MediaSelectionCases
from app.test_cases.media_svg import MediaSvgCases
from app.test_cases.media_transport import MediaTransportCases
from app.test_cases.money_properties import MoneyProperties
from app.test_cases.oauth_transport import OAuthTransportCases
from app.test_cases.payment_rules import PaymentRuleCases
from app.test_cases.portal_uploads import PortalUploadCases
from app.test_cases.portal_values import PortalValueCases
from app.test_cases.receipt_filesystem import DomainReceiptFilesystemCases
from app.test_cases.report_integrity import ReportIntegrityCases
from app.test_cases.site_health_transport import SiteHealthTransportCases
from app.test_cases.source_behavior import SourceBehaviorCases
from app.test_cases.source_coverage_mapping import SourceCoverageMappingCases
from app.test_cases.source_crawl import SourceCrawlCases
from app.test_cases.source_documents import SourceDocumentCases
from app.test_cases.source_http_limits import SourceHttpLimitCases
from app.test_cases.source_preservation import SourcePreservationCases
from app.test_cases.source_process_transport import SourceProcessTransportCases
from app.test_cases.source_resources import SourceResourceCases
from app.test_cases.source_review import SourceReviewCases
from app.test_cases.source_transport import SourceTransportCases
from app.test_cases.update_content import UpdateContentCases
from app.test_cases.worker_bootstrap import WorkerBootstrapCases
from app.test_cases.workflow_failures import WorkflowFailureCases
from app.test_cases.workflow_matching import WorkflowMatchingCases
from app.test_cases.workflow_state import WorkflowStateCases
from app.test_cases.workflow_transport import WorkflowTransportCases
from app.test_cases.workspace_changes import WorkspaceChangeCases
from app.test_cases.workspace_files import WorkspaceFileCases
from app.test_cases.workspace_media import WorkspaceMediaCases
from app.test_cases.workspace_media_plan import WorkspaceMediaPlanCases
from app.test_cases.workspace_sources import WorkspaceSourceCases
from app.unit_phase_groups import phase_groups

groups = [
    (
        "retirement",
        "Vorschau-Löschung und Workflowzuordnung",
        [WorkflowTransportCases, WorkflowMatchingCases, WorkflowStateCases, WorkflowFailureCases],
    ),
    ("billing", "Preise und Rechnungssteller", [BillingValidationCases, MoneyProperties]),
    ("orders", "Bestellung und Rechnungsanschrift", [CustomerOrderCases]),
    (
        "mail",
        "Mailinhalt und sichere Versandbestätigung",
        [MailMessageCases, MailRecoveryTokenCases, MailOutboxCases, GmailClientCases, IncomingMailCases],
    ),
    ("credentials", "Dienstzugänge und Git-Freigaben", [GmailConfigurationCases, GitCredentialCases]),
    ("bank", "Bankdaten und Kontozuordnung", [BankValueCases, BankXmlCases, BankConfigurationCases, BankTransportCases, BankStatementTransportCases]),
    ("agent", "Agentenantwort und Dateigrenzen", [AgentBoundaryCases]),
    (
        "workspace",
        "Arbeitskopie und Originalmedien",
        [WorkspaceFileCases, WorkspaceChangeCases, WorkspaceMediaCases, WorkspaceSourceCases, WorkspaceMediaPlanCases],
    ),
    ("source", "Originalinhalte und Website-Funktionen", [SourceDocumentCases, SourcePreservationCases, SourceBehaviorCases, SourceResourceCases]),
    ("update-content", "Inhalte und Funktionsgrenzen bei Website-Änderungen", [UpdateContentCases]),
    (
        "http",
        "Öffentliche Websites und Mailtransport",
        [
            SourceTransportCases,
            SourceHttpLimitCases,
            SourceCrawlCases,
            SourceProcessTransportCases,
            SiteHealthTransportCases,
            HealthProcessTransportCases,
            GoogleTransportCases,
            OAuthTransportCases,
        ],
    ),
    ("identity", "Domain und unveränderliche Kundenannahme", [DomainIdentityCases]),
    (
        "domain",
        "Domainvorgaben und signierte Bestätigungen",
        [DomainProtocolCases, DomainReceiptCases, DomainReceiptFilesystemCases, DomainDnsCases, DomainDnsFreshnessCases],
    ),
    ("jobs", "Aufträge und sichere Wiederholungen", [JobRuleCases, WorkerBootstrapCases, HostingSamplerCases]),
    ("hosting", "Gemessene Hostingkapazität", [HostingRuleCases, HostingArtifactBoundaryCases]),
    (
        "metrics",
        "Hostingmessungen und Ressourcenwerte",
        [HostingMeasurementCases, HostingResourceValueCases, HostingMeasurementFilesystemCases, HostingHistoryCases],
    ),
    ("frontend", "Frontend-Logik und API-Transport", [FrontendCases]),
    ("access", "Sitzung, CSRF und Anfragevalidierung", [AccessBoundaryCases]),
    ("payments", "Zahlungszuordnung und Erstattungen", [PaymentRuleCases, InvoiceProofCases]),
    (
        "reports",
        "Vollständigkeit und Isolation der Testberichte",
        [ReportIntegrityCases, SourceCoverageMappingCases, SourceReviewCases, LeadStepEvidenceCases]
        + [LeadProgressCases, LeadProgressFileCases, E2EVersionCases],
    ),
    ("portal", "Änderungstexte und tatsächliche Dateianhänge", [PortalValueCases, PortalUploadCases]),
    (
        "media",
        "Medienprozesse und Fehlergrenzen",
        [MediaProcessCases, MediaReportProtocolCases, MediaTransportCases, MediaReferenceCases, MediaSelectionCases, MediaSvgCases],
    ),
    (
        "controller",
        "Eigener Hosting-Controller und Veröffentlichungsgrenzen",
        [ControllerRegistryCases, ControllerCapacityCases, ControllerArtifactCases, ControllerMetricCases, ControllerRouteCases],
    ),
] + phase_groups
