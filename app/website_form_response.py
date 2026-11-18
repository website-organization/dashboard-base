from html import escape

from flask import Response, g, request

messages = {
    "de": (
        "Kontaktformular",
        "Ihre Nachricht wurde entgegengenommen.",
        "Bitte prüfen Sie Ihre Eingabe oder laden Sie die Formularseite neu.",
        "Zurück",
    ),
    "en": ("Contact form", "Your message has been received.", "Please check your input or reload the form page.", "Back"),
    "fr": ("Formulaire de contact", "Votre message a été reçu.", "Vérifiez votre saisie ou rechargez le formulaire.", "Retour"),
    "es": ("Formulario de contacto", "Su mensaje ha sido recibido.", "Revise los datos o vuelva a cargar el formulario.", "Volver"),
    "ru": ("Контактная форма", "Ваше сообщение получено.", "Проверьте введённые данные или перезагрузите форму.", "Назад"),
}


def form_response(language, status=200, path="/"):
    language = language if language in messages else "en"
    title, accepted, error, back = messages[language]
    message = accepted if status == 200 else error
    document = (
        '<!doctype html><html lang="' + language + '"><head><meta charset="UTF-8" />'
        '<meta name="viewport" content="width=device-width,initial-scale=1" /><title>' + title + "</title>"
        "<style>body{font:1.1rem/1.6 system-ui;margin:2rem auto;padding:1rem;max-width:40rem}a{color:#164f88}</style>"
        "</head><body><main><h1>"
        + title
        + '</h1><p role="status">'
        + message
        + '</p><p><a href="'
        + escape(path, quote=True)
        + '">'
        + back
        + "</a></p></main></body></html>"
    )
    response = Response(document, status=status, content_type="text/html; charset=utf-8")
    response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'self'"
    response.headers["Content-Language"] = language
    if status == 429:
        response.headers["Retry-After"] = "60"
    return response


def requested_language():
    language = g.get("website_form_language")
    if isinstance(language, str) and language.split("-", 1)[0].lower() in messages:
        return language.split("-", 1)[0].lower()
    return request.accept_languages.best_match(list(messages)) or "en"
