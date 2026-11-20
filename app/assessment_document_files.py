import os
import stat


def private_document_bytes(path, maximum):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.geteuid() or stat.S_IMODE(metadata.st_mode) != 0o600:
            raise ValueError("Prüfdokument benötigt seine geschützte eigene reguläre Datei")
        if not 0 < metadata.st_size <= maximum:
            raise ValueError("Prüfdokument überschreitet seinen begrenzten eigenen Dateiumfang")
        content = stream.read(maximum + 1)
    if len(content) != metadata.st_size:
        raise ValueError("Prüfdokument wurde während des eigenen Lesens verändert")
    return content
