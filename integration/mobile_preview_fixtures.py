import hashlib
import json
from datetime import UTC, datetime
from types import SimpleNamespace

from sqlalchemy import select

from app.agent_context import build_context
from app.database import database
from app.models import WebsiteBuild, WebsiteHealth
from app.preview_address import preview_url
from app.website_pipeline_state import initial_pipeline
from app.website_publication import published_website
from integration.fixtures import actors, approved_customer


def ready_mobile_preview(case):
    customer = approved_customer(1)
    build = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer.id))
    admin, _ = actors()
    root = case.directory / "previews"
    release = root / customer.slug / "releases" / ("000000000001-" + "a" * 40)
    release.mkdir(parents=True)
    (release / "index.html").write_text("<!doctype html><html><title>Own preview</title><body>Own isolated preview</body></html>")
    publication = {"version": 1, "slug": customer.slug, "commit": "a" * 40, "sequence": 1, "source_tree": "b" * 40}
    (release / ".website-release.json").write_text(json.dumps(publication))
    (root / customer.slug / "current").symlink_to("releases/" + release.name)
    case.application.config["WEBSITE_STORAGE_DIRECTORY"] = str(root)
    publication = published_website(customer.slug)
    _, brief = build_context({"build_id": build.id})
    pipeline = initial_pipeline(7)
    pipeline.update(status="COMPLETED", phase=4)
    phases = {str(phase): {"status": "PASSED", "label": str(phase)} for phase in (0, 2, 7)}
    phases["4"] = {"status": "COMPLETED", "label": "Prüfung"}
    pipeline["rounds"] = [{"number": 1, "phases": phases}]
    build.review = {
        "request": hashlib.sha256(json.dumps(brief, sort_keys=True, ensure_ascii=True).encode()).hexdigest(),
        "source_tree": "b" * 40,
        "independent_website": True,
        "admin_change_ready": True,
        "pipeline": pipeline,
        "checks": {"selective_build": "PASSED"},
        "validated_release": publication,
        "manual_approval": {
            "build_id": build.id,
            "commit": publication["commit"],
            "sequence": 1,
            "approved_at": datetime.now(UTC).isoformat(),
            "approved_by": admin.id,
            "method": "BUTTON",
        },
    }
    customer.preview_status = "READY"
    database.session.add(
        WebsiteHealth(
            slug=customer.slug,
            mode="preview",
            commit_sha=publication["commit"],
            release_sequence=1,
            url=preview_url(customer.slug),
            status="PASSED",
            checked_at=datetime.now(UTC),
            result={"failures": []},
        )
    )
    database.session.commit()
    client = case.application.test_client()
    login = client.post("/api/login", json={"username": admin.username, "password": "Own-Integration-Password!"})
    case.assertEqual(login.status_code, 200)
    return SimpleNamespace(customer=customer, build=build, root=root, release=release, publication=publication, admin=admin, admin_client=client)
