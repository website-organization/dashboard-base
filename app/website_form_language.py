from app.website_form_response import messages


def supported_form_language(value):
    language = value.split("-", 1)[0].lower() if isinstance(value, str) else None
    return language if language in messages else None


def original_form_language(source, form):
    if not isinstance(source, dict) or not isinstance(form, dict):
        return None
    languages = {
        language for page in source.get("pages", []) if form in page.get("forms", []) if (language := supported_form_language(page.get("language")))
    }
    return next(iter(languages)) if len(languages) == 1 else None


def backend_form_language(backend, build, key):
    contract = backend.contracts[key]
    declared = supported_form_language(contract.get("language"))
    if declared:
        return declared
    return original_form_language((build.review or {}).get("source"), contract.get("form"))
