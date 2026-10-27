import base64
import hashlib
import hmac
import secrets
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from flask import current_app

password_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)


def load_master_key(configuration):
    encoded = configuration.get("MASTER_KEY")
    if not encoded and configuration.get("MASTER_KEY_FILE"):
        encoded = Path(configuration["MASTER_KEY_FILE"]).read_text().strip()
    if not encoded:
        raise RuntimeError("Master-Key fehlt")
    try:
        master_key = base64.b64decode(encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True)
    except ValueError as error:
        raise RuntimeError("Ungültiger Master-Key") from error
    if len(master_key) != 32:
        raise RuntimeError("Master-Key muss 32 zufällige Bytes enthalten")
    return master_key


def derive_key(master_key, purpose):
    return HKDF(algorithm=SHA256(), length=32, salt=None, info=purpose.encode()).derive(master_key)


def peppered(password):
    return hmac.new(current_app.config["PASSWORD_PEPPER"], password.encode(), hashlib.sha256).hexdigest()


def hash_password(password):
    return password_hasher.hash(peppered(password))


def verify_admin(password, stored):
    try:
        return password_hasher.verify(stored, peppered(password))
    except VerificationError:
        return False


def encrypt_password(username, password):
    nonce = secrets.token_bytes(12)
    encrypted = AESGCM(current_app.config["FREELANCER_KEY"]).encrypt(nonce, password.encode(), username.encode())
    return encrypted[:-16], nonce, encrypted[-16:]


def decrypt_password(user):
    return (
        AESGCM(current_app.config["FREELANCER_KEY"])
        .decrypt(user.password_nonce, user.password_ciphertext + user.password_tag, user.username.encode())
        .decode()
    )
