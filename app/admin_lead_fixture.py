import secrets
from datetime import UTC, datetime, timedelta

from flask import current_app, g
from sqlalchemy import delete, select

from app.build_progress import check_job_lease
from app.database import database
from app.models import AuditLog, Customer, Job, LeadAssignment, LeadDecision, Target, User
from app.security import decrypt_password, encrypt_password, hash_password


def prepare_lead_fixture():
    check_job_lease(lock=True)
    job = database.session.get(Job, g.job_envelope["id"])
    if job.payload.get("state"):
        return job.payload["state"]
    marker = f"e2e-{job.id}-{secrets.token_hex(6)}"
    users = []
    for role in ["ADMIN", "FREELANCER"]:
        username, password = marker + "-" + role.lower(), secrets.token_urlsafe(24)
        ciphertext, nonce, tag = encrypt_password(username, password)
        user = User(
            username=username,
            role=role,
            password_hash=hash_password(password) if role == "ADMIN" else None,
            password_ciphertext=ciphertext,
            password_nonce=nonce,
            password_tag=tag,
        )
        database.session.add(user)
        database.session.flush()
        users.append(user.id)
    targets = []
    for index in [1, 2]:
        target = Target(
            contact_person=marker + " Kontakt " + str(index),
            url=f"https://{marker}-{index}.example.invalid/",
            email=marker + f"-{index}@example.invalid",
            phone_number="0000000000",
        )
        database.session.add(target)
        database.session.flush()
        database.session.add(LeadAssignment(target_id=target.id, freelancer_id=users[1]))
        targets.append(target.id)
    state = {
        "marker": marker,
        "users": users,
        "targets": targets,
        "task_id": secrets.token_hex(16),
        "expires_at": (datetime.now(UTC) + timedelta(minutes=5)).isoformat(),
    }
    job.payload = {**job.payload, "state": state}
    database.session.commit()
    return state


def lead_browser_request(state):
    users = [database.session.get(User, identifier) for identifier in state["users"]]
    if any(
        not user or user.username != state["marker"] + "-" + role or user.role != role.upper()
        for user, role in zip(users, ["admin", "freelancer"], strict=True)
    ):
        raise ValueError("Eigene Testzugänge fehlen")
    origins = (
        ["http://127.0.0.1:5173", "http://127.0.0.1:5174"]
        if current_app.config.get("ADMIN_TEST_LOCAL")
        else ["https://admin.bievjucs-websites.de", "https://freelancer.bievjucs-websites.de"]
    )
    return {
        "kind": "lead-flow",
        "id": state["task_id"],
        "jobId": g.job_envelope["id"],
        "expiresAt": state["expires_at"],
        "marker": state["marker"],
        "targetIds": state["targets"],
        "origins": origins,
        "users": [{"username": user.username, "password": decrypt_password(user)} for user in users],
    }


def cleanup_lead_fixture(state):
    check_job_lease(lock=True)
    identifiers, targets = state["users"], state["targets"]
    if database.session.scalar(select(Customer.id).where(Customer.target_id.in_(targets))):
        raise ValueError("Unerwarteter Testkunde muss vor der Bereinigung untersucht werden")
    for user in database.session.scalars(select(User).where(User.id.in_(identifiers))):
        if not user.username.startswith(state["marker"] + "-"):
            raise ValueError("Fremder Nutzer darf nicht bereinigt werden")
    for target in database.session.scalars(select(Target).where(Target.id.in_(targets))):
        if not target.contact_person.startswith(state["marker"] + " Kontakt "):
            raise ValueError("Fremder Lead darf nicht bereinigt werden")
    database.session.execute(delete(LeadDecision).where(LeadDecision.freelancer_id == identifiers[1], LeadDecision.target_id.in_(targets)))
    database.session.execute(delete(LeadAssignment).where(LeadAssignment.freelancer_id == identifiers[1], LeadAssignment.target_id.in_(targets)))
    database.session.execute(delete(AuditLog).where(AuditLog.actor_id.in_(identifiers)))
    database.session.execute(delete(Target).where(Target.id.in_(targets)))
    database.session.execute(delete(User).where(User.id.in_(identifiers)))
    database.session.commit()
