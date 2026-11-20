import hashlib
import os
from datetime import UTC, datetime, timedelta
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from app.agent_workspace import AgentWorkspace
from app.job_deferred import JobDeferred
from app.original_catalogue_storage import prepare_original_catalogue
from app.presentation_received import presentation_identifier
from app.rebuild_plan_execution import prepare_rebuild_plans
from app.source_audit_execution import prepare_original_audit
from integration.rebuild_plan_fixture import rebuild_proposal, rebuild_review
from integration.source_audit_fixture import original_audit_fixture, original_audit_proof, publish_original_audit_proof
from integration.support import IntegrationCase


def presentation_fixture(case):
    IntegrationCase.setUp(case)
    context = case.application.app_context()
    context.push()
    case.addCleanup(context.pop)
    capture = patch("app.source_capture_archive.capture", None)
    capture.start()
    case.addCleanup(capture.stop)
    case.build, case.progress, _, case.responses = original_audit_fixture(case)
    with case.assertRaises(JobDeferred):
        prepare_original_audit(case.progress)
    publish_original_audit_proof(case.progress, case.responses, original_audit_proof(case.progress, case.responses))
    prepare_original_audit(case.progress)
    prepare_original_catalogue(case.progress)
    case.workspace = AgentWorkspace(case.directory / "workspace", "own-source")
    for target, side_effect in [
        ("assess_rebuild_proposal", rebuild_proposal),
        ("assess_rebuild_review", lambda context, plan, images: rebuild_review()),
    ]:
        boundary = patch("app.rebuild_plan_execution." + target, side_effect=side_effect)
        boundary.start()
        case.addCleanup(boundary.stop)
    prepare_rebuild_plans(case.progress, case.workspace, [])
    identity = {"build_id": case.build.id, "commit": "a" * 40, "sequence": 1, "source_tree": "b" * 40}
    response = {
        "files": [{"path": "index.html", "content": '<html lang="de"><title>Original</title><body><p>Originalinhalt</p></body></html>'}],
        "delete": [],
    }
    case.progress.save("SOURCE_FUNCTIONS", source_presentation_policy=1, response=response, function_execution={"identity": identity})
    case.current = {"id": "c" * 32, "expires_at": (datetime.now(UTC) + timedelta(minutes=15)).isoformat()}
    case.page = {"source_page": 0, "path": "index.html"}
    case.checked = datetime.now(UTC)
    case.application.config["MOCK_BROWSER_UID"] = os.geteuid()
    case.proof = {"views": []}
    for width in [1440, 390]:
        tiles = []
        for index, top in enumerate([0, 800]):
            image = BytesIO()
            Image.new("RGB", (width, 1000), "blue" if index else "red").save(image, format="JPEG")
            content = image.getvalue()
            name = f"{presentation_identifier(case.current['id'])}-{width}-{index:03}.jpg"
            path = case.responses / name
            path.write_bytes(content)
            path.chmod(0o640)
            tiles.append({"top": top, "image": {"file": name, "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}})
        case.proof["views"].append(
            {"width": width, "presentation": [{"path": "index.html", "height": 1800, "viewport_height": 1000, "tiles": tiles}]}
        )
    case.checked = datetime.now(UTC)


def presentation_assessment():
    return {"layout_readable": True, "media_usable": True, "plan_followed": True, "improvement_visible": True, "uncertain": False, "findings": []}
