from pathlib import PurePosixPath
from urllib.parse import urlsplit

from app.download_filename import native_response_filename, response_download_filename, valid_download_filename


def binary_download_filename(record, element, page_url):
    filename = native_response_filename(record.get("filename"))
    if filename is not None:
        return filename
    final = record.get("final_url")
    if not isinstance(final, str) or urlsplit(final).scheme not in {"https", "http"}:
        raise ValueError("Downloadname benötigt die tatsächlich geprüfte finale Originaladresse")
    source, page = urlsplit(final), urlsplit(page_url)
    same_origin = (source.scheme, source.hostname, source.port) == (page.scheme, page.hostname, page.port)
    attribute = element.get("attributes", {}).get("download")
    if attribute and same_origin:
        if not valid_download_filename(attribute) or attribute != attribute.strip():
            raise ValueError("Originaler Download-Dateiname ist nicht eindeutig begrenzt")
        extension = PurePosixPath(attribute).suffix.lower()
        expected = record.get("extension")
        if not isinstance(expected, str) or extension not in {"", expected}:
            raise ValueError("Download-Attribut benötigt seinen gesonderten ursprünglichen Dateityp-Nachweis")
        filename = attribute + (expected if not extension else "")
    else:
        filename = response_download_filename("", final, record.get("extension"))
    if not valid_download_filename(filename):
        raise ValueError("Originaler Download-Dateiname überschreitet die erlaubte Grenze")
    return filename
