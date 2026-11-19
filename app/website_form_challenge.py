import hashlib
import hmac
import re
import secrets
import time
from io import BytesIO
from urllib.parse import urlsplit

from flask import abort, current_app, request
from itsdangerous import BadData, URLSafeTimedSerializer
from PIL import Image, ImageDraw, ImageFont


def challenge_serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="website-form-challenge-v1")


def answer_digest(nonce, answer):
    return hmac.new(current_app.secret_key, (nonce + ":" + answer.strip().upper()).encode(), hashlib.sha256).hexdigest()


def challenge_cookie(key):
    return "website_form_" + key[:16]


def create_challenge(backend, key, publication, identity):
    answer = "".join(secrets.choice("23456789ABCDEFGHJKMNPQRSTUVXYZ") for _ in range(6))
    nonce = secrets.token_hex(32)
    referring = urlsplit(request.referrer or "")
    path = referring.path if referring.netloc == request.host and re.fullmatch(r"/[A-Za-z0-9_./-]*", referring.path) else "/"
    payload = {
        "backend": backend.build_id,
        "key": key,
        "version": backend.version,
        "identity": identity,
        "publication": publication,
        "nonce": nonce,
        "answer": answer_digest(nonce, answer),
        "at": time.time(),
        "path": path,
    }
    image = Image.new("RGB", (220, 64), "#f8fafc")
    drawing = ImageDraw.Draw(image)
    for _ in range(12):
        drawing.line(tuple(secrets.randbelow(220 if index % 2 == 0 else 64) for index in range(4)), fill="#b9c8d6", width=1)
    font = ImageFont.load_default(size=30)
    for index, character in enumerate(answer):
        drawing.text((12 + index * 32, 12 + secrets.randbelow(8)), character, font=font, fill="#152d48")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue(), challenge_serializer().dumps(payload), answer


def read_challenge(backend, key, publication, identity, supplied):
    if request.headers.get("Origin") != request.host_url.rstrip("/"):
        abort(403, "Bitte senden Sie das Formular direkt von der Vorschauseite.")
    try:
        value = challenge_serializer().loads(request.cookies.get(challenge_cookie(key), ""), max_age=600)
    except BadData:
        abort(400, "Der Sicherheitscode ist abgelaufen. Bitte laden Sie die Formularseite neu.")
    expected = {"backend": backend.build_id, "key": key, "version": backend.version, "identity": identity, "publication": publication}
    if not isinstance(value, dict) or any(value.get(name) != selected for name, selected in expected.items()):
        abort(403, "Der Sicherheitscode gehört nicht zu dieser Vorschau.")
    if not isinstance(value.get("at"), (float, int)) or not 2 <= time.time() - value["at"] <= 600:
        abort(400, "Bitte warten Sie kurz und senden Sie das Formular erneut.")
    if supplied.get("website_url") or not hmac.compare_digest(value["answer"], answer_digest(value["nonce"], supplied.get("f_sicherheitscode", ""))):
        abort(400, "Der Sicherheitscode stimmt nicht. Bitte prüfen Sie Ihre Eingabe.")
    return value
