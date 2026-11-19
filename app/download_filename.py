from email.message import Message


def valid_download_filename(value):
    return value is None or (
        isinstance(value, str)
        and 0 < len(value) <= 240
        and value not in {".", ".."}
        and not any(character in "/\\" or ord(character) < 32 or ord(character) == 127 for character in value)
    )


def response_download_filename(disposition):
    if not isinstance(disposition, str) or len(disposition) > 8192:
        raise ValueError("Originaldownload besitzt keine begrenzte Dateinamen-Angabe")
    message = Message()
    message["Content-Disposition"] = disposition
    filename = message.get_filename()
    if not valid_download_filename(filename):
        raise ValueError("Originaldownload benötigt einen begrenzten Dateinamen ohne Verzeichnispfad")
    return filename
