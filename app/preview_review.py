from datetime import UTC, datetime, timedelta

from flask import current_app
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.website_publication import PublicationUnavailable, published_website


def review_serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="website-admin-review-v1")


def review_credentials(publication):
    slug, commit = publication["slug"], publication["commit"]
    return {
        "slug": slug,
        "url": f"https://{slug}.bievjucs-websites.de",
        "username": "review",
        "password": review_serializer().dumps({"slug": slug, "commit": commit}),
        "expires_at": (datetime.now(UTC) + timedelta(minutes=30)).isoformat(),
        "commit": commit,
        "published_at": publication["published_at"],
    }


def valid_review_access(slug, password, publication=None):
    if not isinstance(password, str) or len(password) > 2000:
        return False
    try:
        values = review_serializer().loads(password, max_age=1800)
        publication = publication or published_website(slug)
    except (BadSignature, PublicationUnavailable):
        return False
    return bool(publication and values == {"slug": slug, "commit": publication["commit"]})


def review_available(slug):
    try:
        return bool(published_website(slug))
    except PublicationUnavailable:
        return False
