from app.local_preview_configuration import local_preview_enabled


def customer_portal_url(path):
    origin = "http://localhost:5000" if local_preview_enabled() else "https://kunden.bievjucs-websites.de"
    return origin + path


def administration_url():
    return "http://localhost:5173" if local_preview_enabled() else "https://admin.bievjucs-websites.de"


def admin_review_url(code):
    if local_preview_enabled():
        return customer_portal_url(f"/portal/review/{code}")
    return administration_url() + f"/api/admin/reviews/{code}/open"
