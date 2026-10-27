import hmac
import secrets

from faker import Faker
from flask import Blueprint, abort, current_app, g, jsonify, session
from sqlalchemy import select, text

from app.access import require_role
from app.database import database
from app.models import AuditLog, User
from app.requests import json_body
from app.security import decrypt_password, encrypt_password, hash_password, verify_admin

authentication = Blueprint("authentication", __name__, url_prefix="/api")
names = Faker("de_DE")


def user_response(user):
    return {"id": user.id, "username": user.username, "role": user.role, "csrf_token": session["csrf_token"]}


@authentication.post("/login")
def login():
    body = json_body({"username", "password"})
    username, password = body.get("username"), body.get("password")
    if not isinstance(username, str) or not isinstance(password, str) or not 1 <= len(username) <= 80 or not 10 <= len(password) <= 256:
        abort(400, "Nutzername oder Passwort ungültig")
    database.session.execute(text("SELECT pg_advisory_xact_lock(84751001)"))
    if database.session.scalar(select(User.id).limit(1)) is None:
        if not current_app.config["INITIAL_ADMIN_BOOTSTRAP"]:
            abort(403, "Ersteinrichtung nicht freigeschaltet")
        if len(password) < 12:
            abort(400, "Admin-Passwort muss mindestens 12 Zeichen enthalten")
        user = User(username=username, role="ADMIN", bootstrap_slot=1, password_hash=hash_password(password))
        database.session.add(user)
        database.session.flush()
        database.session.add(AuditLog(actor_id=user.id, action="ADMIN_BOOTSTRAP", entity=str(user.id)))
        valid = True
    else:
        user = database.session.scalar(select(User).where(User.username == username))
        valid = bool(
            user
            and (
                verify_admin(password, user.password_hash)
                if user.role == "ADMIN"
                else hmac.compare_digest(password.encode(), decrypt_password(user).encode())
            )
        )
    if not valid:
        database.session.rollback()
        abort(401, "Anmeldung fehlgeschlagen")
    database.session.commit()
    session.clear()
    session.update(user_id=user.id, csrf_token=secrets.token_urlsafe(32))
    session.permanent = True
    return jsonify(user_response(user))


@authentication.get("/session")
@require_role()
def current_session():
    return jsonify(user_response(g.user))


@authentication.post("/logout")
@require_role()
def logout():
    session.clear()
    return "", 204


@authentication.post("/freelancers")
@require_role("ADMIN")
def create_freelancer():
    database.session.execute(text("SELECT pg_advisory_xact_lock(84751002)"))
    while True:
        username = names.user_name()
        if database.session.scalar(select(User.id).where(User.username == username)) is None:
            break
    password = secrets.token_urlsafe(8)[:10]
    ciphertext, nonce, tag = encrypt_password(username, password)
    user = User(username=username, role="FREELANCER", password_ciphertext=ciphertext, password_nonce=nonce, password_tag=tag)
    database.session.add(user)
    database.session.flush()
    database.session.add(AuditLog(actor_id=g.user.id, action="CREATE_FREELANCER", entity=str(user.id)))
    database.session.commit()
    return jsonify(id=user.id, username=username, password=password), 201


@authentication.get("/freelancers")
@require_role("ADMIN")
def freelancers():
    users = database.session.scalars(select(User).where(User.role == "FREELANCER").order_by(User.id)).all()
    return jsonify([{"id": user.id, "username": user.username, "password": decrypt_password(user)} for user in users])
