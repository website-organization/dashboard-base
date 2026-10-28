import re

from flask import Blueprint, Response

from app.demo_retirement import retirement_authorized

demo_cleanup = Blueprint("demo_cleanup", __name__, url_prefix="/api")


@demo_cleanup.get("/demo-retirements/<operation>/authorize")
def authorize_retirement(operation):
    if not re.fullmatch(r"[0-9a-f]{32}", operation) or not retirement_authorized(operation):
        return Response(status=403)
    return Response(status=204)
