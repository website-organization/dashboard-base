from app.test_cases.agent_content_images import AgentContentImageCases
from app.test_cases.cms_image_variants import CmsImageVariantCases
from app.test_cases.download_filename import DownloadFilenameCases
from app.test_cases.download_migrations import DownloadMigrationCases
from app.test_cases.download_recovery_links import DownloadRecoveryLinkCases
from app.test_cases.image_information import ImageInformationCases
from app.test_cases.image_job_output import ImageJobOutputCases
from app.test_cases.image_quality import ImageQualityCases
from app.test_cases.media_downloads import MediaDownloadCases
from app.test_cases.media_http import MediaHttpCases
from app.test_cases.media_pdf import MediaPdfCases
from app.test_cases.media_processes import MediaProcessCases
from app.test_cases.media_references import MediaReferenceCases
from app.test_cases.media_report_protocol import MediaReportProtocolCases
from app.test_cases.media_selection import MediaSelectionCases
from app.test_cases.media_svg import MediaSvgCases
from app.test_cases.media_transport import MediaTransportCases
from app.test_cases.missing_source_images import MissingSourceImageCases
from app.test_cases.named_image_variants import NamedImageVariantCases
from app.test_cases.named_variant_selection import NamedVariantSelectionCases
from app.test_cases.panorama_projection import PanoramaProjectionCases
from app.test_cases.panorama_reference import PanoramaReferenceCases
from app.test_cases.panorama_variant_candidates import PanoramaVariantCandidateCases
from app.test_cases.restoration_canvas import RestorationCanvasCases
from app.test_cases.source_image_recovery import SourceImageRecoveryCases

media_groups = [
    (
        "media",
        "Medienprozesse und Fehlergrenzen",
        [
            MediaProcessCases,
            MediaDownloadCases,
            ImageQualityCases,
            CmsImageVariantCases,
            SourceImageRecoveryCases,
            MissingSourceImageCases,
            NamedImageVariantCases,
            NamedVariantSelectionCases,
            RestorationCanvasCases,
            ImageInformationCases,
            AgentContentImageCases,
            PanoramaProjectionCases,
            PanoramaReferenceCases,
            PanoramaVariantCandidateCases,
            ImageJobOutputCases,
            MediaReportProtocolCases,
            MediaTransportCases,
            DownloadFilenameCases,
            DownloadMigrationCases,
            DownloadRecoveryLinkCases,
            MediaReferenceCases,
            MediaSelectionCases,
            MediaSvgCases,
            MediaHttpCases,
            MediaPdfCases,
        ],
    )
]
