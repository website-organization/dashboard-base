from app.agent_files import website_slug
from app.local_preview_configuration import local_preview_enabled


def preview_hostname(slug):
    value = website_slug(slug)
    if len(value) > 63:
        raise ValueError("Vorschau-Slug überschreitet die DNS-Labelgrenze")
    return value + ".preview.localhost:5443" if local_preview_enabled() else "vorschau." + value + ".bievjucs-websites.de"


def preview_url(slug):
    return "https://" + preview_hostname(slug)
