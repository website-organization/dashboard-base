import re
import secrets

customer_code_default = "left(translate(encode(sha256(uuid_send(gen_random_uuid())), 'base64'), '+/', '-_'), 10)"


def new_customer_code():
    return secrets.token_urlsafe(8)[:10]


def valid_customer_code(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{10}", value) is not None
