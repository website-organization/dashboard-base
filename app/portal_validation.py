import re
import unicodedata


def validated_prompt(value, attachment_reply=False):
    if attachment_reply and not value:
        value = "Der angeforderte Anhang ist beigefügt."
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 12000:
        raise ValueError("Bitte beschreiben Sie die gewünschte Änderung mit höchstens 12000 Zeichen.")
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise ValueError("Der Änderungstext enthält ungültige Zeichen.") from None
    if any(unicodedata.category(character) == "Cc" and character not in "\n\r\t" for character in value):
        raise ValueError("Der Änderungstext enthält nicht erlaubte Steuerzeichen.")
    return value.strip()


def validated_request_key(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{32}", value):
        raise ValueError("Der Auftragsschlüssel ist ungültig. Bitte laden Sie die Seite neu.")
    return value
