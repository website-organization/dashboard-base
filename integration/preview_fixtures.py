import hashlib
import json
import secrets
from datetime import UTC, datetime
from types import SimpleNamespace

from app.agent_context import build_context
from app.database import database
from app.models import WebsiteBuild, WebsiteHealth
from app.preview_address import preview_url
from app.preview_requirements import manual_checks, required_build_checks
from app.website_publication import published_website
from integration.acceptance_fixtures import verified_acceptance
from integration.fixtures import actors, approved_customer


def ready_preview(case, index=1):
    customer = approved_customer(index)
    customer.slug = "own-preview-" + secrets.token_hex(6)
    build = WebsiteBuild(id=2000000000 + secrets.randbelow(1000000), customer_id=customer.id, status="PUSHED", commit_sha="a" * 40)
    database.session.add(build)
    database.session.flush()
    _, brief = build_context({"build_id": build.id})
    build.review = {
        "request": hashlib.sha256(json.dumps(brief, sort_keys=True, ensure_ascii=True).encode()).hexdigest(),
        "source_tree": "b" * 40,
        "checks": dict.fromkeys(required_build_checks(build), "PASSED"),
    }
    root = case.directory / "previews"
    root.mkdir(mode=0o700, exist_ok=True)
    case.application.config["WEBSITE_STORAGE_DIRECTORY"] = str(root)
    locks = root / ".locks"
    locks.mkdir(mode=0o700, exist_ok=True)
    (locks / (customer.slug + ".lock")).touch(mode=0o600)
    release = root / customer.slug / "releases" / ("000000000001-" + "a" * 40)
    release.mkdir(parents=True)
    (release / "index.html").write_text("<!doctype html><html><title>Own preview</title><body>Own isolated preview</body></html>")
    (release / ".website-release.json").write_text(
        json.dumps(
            {
                "version": 1,
                "slug": customer.slug,
                "commit": "a" * 40,
                "sequence": 1,
                "source_tree": "b" * 40,
            }
        )
    )
    (root / customer.slug / "current").symlink_to("releases/" + release.name)
    publication = published_website(customer.slug)
    review = dict(build.review)
    review["acceptance"] = verified_acceptance(review, publication)
    build.review = review
    health = WebsiteHealth(
        slug=customer.slug,
        mode="preview",
        commit_sha=publication["commit"],
        release_sequence=publication["sequence"],
        url=preview_url(customer.slug),
        status="PASSED",
        checked_at=datetime.now(UTC),
        result={"failures": []},
    )
    database.session.add(health)
    database.session.commit()
    admin, _ = actors()
    admin_client = case.application.test_client()
    login = admin_client.post("/api/login", json={"username": admin.username, "password": "Own-Integration-Password!"})
    case.assertEqual(login.status_code, 200)
    approval = {
        "build_id": build.id,
        "commit": publication["commit"],
        "sequence": publication["sequence"],
        "confirmed": True,
        "checks": dict.fromkeys(manual_checks, True),
    }
    response = admin_client.post("/api/websites/" + customer.slug + "/approval", json=approval, headers={"X-CSRF-Token": login.json["csrf_token"]})
    case.assertEqual(response.status_code, 200, response.json)
    case.client.get("/portal/login")
    with case.client.session_transaction() as session:
        csrf = session["portal_csrf"]
    case.assertEqual(case.client.post("/portal/login", data={"customer_code": customer.access_code, "csrf_token": csrf}).status_code, 303)
    state = case.client.get("/portal/state")
    case.assertEqual(state.status_code, 200)
    case.assertTrue(state.json["preview_available"])
    return SimpleNamespace(
        customer=customer,
        build=build,
        publication=publication,
        release=release,
        root=root,
        health=health,
        token=state.json["acceptance_token"],
        csrf=state.json["csrf_token"],
        admin=admin,
        admin_client=admin_client,
        admin_csrf=login.json["csrf_token"],
    )
