from email.message import Message
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit


def valid_download_filename(value):
    return value is None or (
        isinstance(value, str)
        and 0 < len(value) <= 240
        and value not in {".", ".."}
        and not any(character in "/\\" or ord(character) < 32 or ord(character) == 127 for character in value)
    )


def native_response_filename(value):
    if isinstance(value, str):
        try:
            return value.encode("latin-1").decode("utf-8")
        except UnicodeError:
            return value
    return value


def response_download_filename(disposition, url=None, extension=None):
    if not isinstance(disposition, str) or len(disposition) > 8192:
        raise ValueError("Originaldownload besitzt keine begrenzte Dateinamen-Angabe")
    message = Message()
    message["Content-Disposition"] = disposition
    filename = native_response_filename(message.get_filename())
    if filename is None and url is not None:
        filename = unquote(urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1]) or "download"
        if extension and PurePosixPath(filename).suffix.lower() in {".php", ".asp", ".aspx", ".cgi"}:
            filename = PurePosixPath(filename).stem + extension
        if extension and not PurePosixPath(filename).suffix:
            filename += extension
    if not valid_download_filename(filename):
        raise ValueError("Originaldownload benötigt einen begrenzten Dateinamen ohne Verzeichnispfad")
    return filename
