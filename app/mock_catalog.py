from app.interactive_definition import interactive_definition, interactive_slug

mock_definitions = {
    "target-mock-site-01": {
        "name": "target_mock_site_01",
        "contact_person": "target_mock_site_01 · Mara Muster",
        "email": "bievjucs.websites+target-mock-01@gmail.com",
        "phone_number": "+49 0000 000001",
    },
    "target-mock-site-02": {
        "name": "target_mock_site_02",
        "contact_person": "target_mock_site_02 · Tom Test",
        "email": "bievjucs.websites+target-mock-02@gmail.com",
        "phone_number": "+49 0000 000002",
    },
}
all_mock_definitions = {**mock_definitions, interactive_slug: interactive_definition}
mock_original_slugs = frozenset(slug + "-original" for slug in all_mock_definitions)
mock_live_hostnames = frozenset("live-" + slug + ".bievjucs-websites.de" for slug in all_mock_definitions)


def mock_original_url(slug):
    if slug not in all_mock_definitions:
        raise ValueError("Unbekannte Mock-Website")
    return "https://" + slug + "-original.bievjucs-websites.de/"


def mock_live_hostname(slug):
    if slug not in all_mock_definitions:
        raise ValueError("Unbekannte Mock-Website")
    return "live-" + slug + ".bievjucs-websites.de"
