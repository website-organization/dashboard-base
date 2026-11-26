from app.test_cases.assessment_documents import AssessmentDocumentCases
from app.test_cases.download_received import DownloadReceivedCases
from app.test_cases.function_built_plan import FunctionBuiltPlanCases
from app.test_cases.function_case_protocol import FunctionCaseProtocolCases
from app.test_cases.function_downloads import FunctionDownloadCases
from app.test_cases.function_result_protocol import FunctionResultProtocolCases
from app.test_cases.html_downloads import HtmlDownloadCases
from app.test_cases.panorama_function_protocol import PanoramaFunctionProtocolCases
from app.test_cases.panorama_loading import PanoramaLoadingCases
from app.test_cases.panorama_snapshot import PanoramaSnapshotCases
from app.test_cases.presentation_panorama_paths import PresentationPanoramaPathCases
from app.test_cases.presentation_partitions import PresentationPartitionCases
from app.test_cases.rebuild_module_imports import RebuildModuleImportCases
from app.test_cases.rebuild_source_projection import RebuildSourceProjectionCases
from app.test_cases.source_behavior import SourceBehaviorCases
from app.test_cases.source_catalog import SourceCatalogCases, SourceCatalogTransportCases
from app.test_cases.source_collection_proof import SourceCollectionProofCases
from app.test_cases.source_content import SourceContentCases
from app.test_cases.source_documents import SourceDocumentCases
from app.test_cases.source_embeds import SourceEmbedCases
from app.test_cases.source_function_components import SourceFunctionComponentCases
from app.test_cases.source_function_evidence import SourceFunctionEvidenceCases
from app.test_cases.source_function_files import SourceFunctionFileCases
from app.test_cases.source_function_inventory import SourceFunctionInventoryCases
from app.test_cases.source_function_libraries import SourceFunctionLibraryCases
from app.test_cases.source_function_plan import SourceFunctionPlanCases
from app.test_cases.source_function_release import SourceFunctionReleaseCases
from app.test_cases.source_function_review import SourceFunctionReviewCases
from app.test_cases.source_images import SourceImageCases
from app.test_cases.source_link_corrections import SourceLinkCorrectionCases
from app.test_cases.source_link_references import SourceLinkReferenceCases
from app.test_cases.source_map_bindings import SourceMapBindingCases
from app.test_cases.source_map_collection import SourceMapCollectionCases
from app.test_cases.source_maps import SourceMapCases
from app.test_cases.source_media_links import SourceMediaLinkCases
from app.test_cases.source_media_scope import SourceMediaScopeCases
from app.test_cases.source_navigation_forms import SourceNavigationFormCases
from app.test_cases.source_page_scope import SourcePageScopeCases
from app.test_cases.source_panorama import SourcePanoramaCases
from app.test_cases.source_preservation import SourcePreservationCases
from app.test_cases.source_resources import SourceResourceCases
from app.test_cases.source_runtime_links import SourceRuntimeLinkCases
from app.test_cases.source_sessions import SourceSessionCases
from app.test_cases.source_text_sections import SourceTextSectionCases
from app.test_cases.source_umap_assets import SourceUmapAssetCases
from app.test_cases.static_text_targets import StaticTextTargetCases
from app.test_cases.textarea_values import TextareaValueCases

source_groups = [
    (
        "source",
        "Originalinhalte und Website-Funktionen",
        [
            SourceDocumentCases,
            SourceContentCases,
            SourceCollectionProofCases,
            SourcePreservationCases,
            SourceLinkCorrectionCases,
            SourceNavigationFormCases,
            SourcePageScopeCases,
            SourceBehaviorCases,
            SourceCatalogCases,
            SourceCatalogTransportCases,
            SourceFunctionInventoryCases,
            SourceFunctionLibraryCases,
            SourceEmbedCases,
            SourcePanoramaCases,
            FunctionCaseProtocolCases,
            FunctionDownloadCases,
            HtmlDownloadCases,
            DownloadReceivedCases,
            FunctionResultProtocolCases,
            PanoramaFunctionProtocolCases,
            PanoramaLoadingCases,
            PanoramaSnapshotCases,
            PresentationPanoramaPathCases,
            PresentationPartitionCases,
            AssessmentDocumentCases,
            SourceImageCases,
            RebuildModuleImportCases,
            RebuildSourceProjectionCases,
            SourceFunctionPlanCases,
            FunctionBuiltPlanCases,
            SourceMapCases,
            SourceMapCollectionCases,
            SourceMapBindingCases,
            StaticTextTargetCases,
            SourceFunctionComponentCases,
            SourceFunctionEvidenceCases,
            SourceFunctionFileCases,
            SourceFunctionReviewCases,
            SourceFunctionReleaseCases,
            SourceResourceCases,
            SourceRuntimeLinkCases,
            TextareaValueCases,
            SourceSessionCases,
            SourceTextSectionCases,
            SourceLinkReferenceCases,
            SourceMediaLinkCases,
            SourceMediaScopeCases,
            SourceUmapAssetCases,
        ],
    )
]
