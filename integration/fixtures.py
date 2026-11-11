import hashlib
from datetime import UTC, datetime, timedelta

from app.database import database
from app.models import Customer, PortalRequest, PortalUpload, Target, UpdateRequest, User, WebsiteBuild
from app.preview_requirements import manual_checks
from app.security import encrypt_password, hash_password


def actors():
    admin = User(username="own-integration-admin", role="ADMIN", password_hash=hash_password("Own-Integration-Password!"))
    encrypted, nonce, tag = encrypt_password("own-integration-freelancer", "Own-Freelancer-Password!")
    freelancer = User(username="own-integration-freelancer", role="FREELANCER", password_ciphertext=encrypted, password_nonce=nonce, password_tag=tag)
    database.session.add_all([admin, freelancer])
    database.session.commit()
    return admin, freelancer


def approved_customer(index):
    target = Target(
        url="https://example.org",
        contact_person=f"Own integration {index}",
        email="own@example.invalid",
        phone_number="",
        email_approved=True,
        telephone_status="EMAIL_APPROVED",
        consent_at=datetime.now(UTC),
    )
    database.session.add(target)
    database.session.flush()
    customer = Customer(
        id=f"own{index:05}",
        access_code=f"OwnCode{index:03}",
        target_id=target.id,
        slug=f"own-integration-{index}",
        demo_first_published_at=datetime.now(UTC),
        demo_expires_at=datetime.now(UTC) + timedelta(days=14),
    )
    database.session.add(customer)
    database.session.flush()
    build = WebsiteBuild(
        customer_id=customer.id,
        status="PUSHED",
        commit_sha="a" * 40,
        review={"manual_approval": {"approved_at": datetime.now(UTC).isoformat(), "checks": dict.fromkeys(manual_checks, True)}},
    )
    database.session.add(build)
    database.session.commit()
    return customer


def customer_upload(customer, content=b"own-isolated-content"):
    update = UpdateRequest(customer_id=customer.id, message_id="own:" + customer.id, content="Own isolated prompt")
    database.session.add(update)
    database.session.flush()
    request = PortalRequest(
        customer_id=customer.id, update_request_id=update.id, request_key="a" * 32, prompt="Own isolated prompt", content_sha256="0" * 64
    )
    database.session.add(request)
    database.session.flush()
    upload = PortalUpload(
        request_id=request.id, filename="own.txt", content_type="text/plain", content=content, sha256=hashlib.sha256(content).hexdigest()
    )
    database.session.add(upload)
    database.session.commit()
    return upload
