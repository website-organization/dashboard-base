from app.agent_files import website_slug


def preview_hostname(slug):
    value = website_slug(slug)
    if len(value) > 63:
        raise ValueError("Vorschau-Slug überschreitet die DNS-Labelgrenze")
    return "vorschau." + value + ".bievjucs-websites.de"


def preview_url(slug):
    return "https://" + preview_hostname(slug)
