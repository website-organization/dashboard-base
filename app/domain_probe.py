import base64
import hashlib
from pathlib import Path

from flask import current_app
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.domain_publication import pinned_publication
from app.domain_state import current_domain_dns, domain_payment
from app.site_health_process import collect_site_health
from app.website_publication import publication_root


def probe_serializer():
    return URLSafeTimedSerializer(current_app.config["DOMAIN_DEPLOYMENT_KEY"], salt="domain-route-probe-v1")


def probe_context(domain):
    intent = (domain.publish_request or {}).get("intent", {})
    publication = intent.get("publication") or {}
    return {
        "domain_id": domain.id,
        "generation": domain.publish_generation,
        "hostname": domain.hostname,
        "commit": publication.get("commit"),
        "sequence": publication.get("sequence"),
    }


def valid_domain_probe(customer, domain, header):
    try:
        scheme, value = header.split(" ", 1)
        username, token = base64.b64decode(value, validate=True).decode().split(":", 1)
        if scheme.lower() != "basic" or username != "deployment" or len(token) > 2000:
            return None
        context = probe_serializer().loads(token, max_age=300)
    except (ValueError, UnicodeError, BadSignature):
        return None
    intent = (domain.publish_request or {}).get("intent", {})
    if context != probe_context(domain) or not intent.get("enabled") or not domain_payment(customer) or not current_domain_dns(domain):
        return None
    if intent.get("verification_digest") != hashlib.sha256(domain.verification_token.encode()).hexdigest():
        return None
    publication = pinned_publication(intent.get("publication"))
    return publication if publication["slug"] == customer.slug else None


def probe_domain(customer, domain):
    publication = pinned_publication(domain.publish_request["intent"]["publication"])
    release = f"{publication['sequence']:012d}-{publication['commit']}"
    index = publication_root() / publication["slug"] / "releases" / release / "index.html"
    digest = hashlib.sha256(Path(index).read_bytes()).hexdigest()
    token = probe_serializer().dumps(probe_context(domain))
    authorization = "Basic " + base64.b64encode(("deployment:" + token).encode()).decode()
    result = collect_site_health("https://" + domain.hostname, authorization, anonymous_status=200 if customer.live else 403)
    response = result["responses"].get("https", {})
    failures = ["DOMAIN_ACCESS_MISMATCH" if entry == "PREVIEW_AUTH_FAILED" else entry for entry in result["failures"]]
    if response.get("release") != release or response.get("content_sha256") != digest:
        failures.append("DOMAIN_ROUTE_MISMATCH")
    return {**result, "status": "FAILED" if failures else "PASSED", "failures": failures}
