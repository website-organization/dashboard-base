import json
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


def unread_document_ranges(path, lengths):
    ranges = {identifier: [] for identifier in lengths}
    try:
        content = private_document_bytes(path, 4 * 1024 * 1024)
    except FileNotFoundError:
        content = b""
    lines = content.splitlines()
    for line in lines:
        record = json.loads(line)
        if set(record) != {"id", "start", "end"} or record["id"] not in ranges:
            raise ValueError("Dokumentauslieferung enthält fremde Lesebereiche")
        start, end = record["start"], record["end"]
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= lengths[record["id"]]:
            raise ValueError("Dokumentauslieferung enthält ungültige Lesebereiche")
        ranges[record["id"]].append((start, end))
    missing = {}
    for identifier, entries in ranges.items():
        gaps, covered = [], 0
        for start, end in sorted(entries):
            if start > covered:
                gaps.append((covered, start))
            covered = max(covered, end)
        if covered < lengths[identifier]:
            gaps.append((covered, lengths[identifier]))
        if gaps:
            missing[identifier] = gaps
    return missing, len(lines)
