import re
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit


def original_page_path(path):
    return re.sub(r"-(?:part|abschnitt)-[1-9][0-9]*\.html\Z", ".html", path)


def source_page_documents(path, documents, additional_paths=()):
    base = PurePosixPath(path)
    section = re.compile(re.escape(str(base.with_suffix(""))) + r"-(?:part|abschnitt)-[1-9][0-9]*\.html")
    found, pending = {}, [path, *additional_paths]
    while pending:
        current = pending.pop()
        if current in found or current not in documents:
            continue
        page = documents[current]
        found[current] = page
        for link in page["links"]:
            address = urlsplit(link["url"])
            target = unquote(address.path.lstrip("/"))
            if address.hostname == "website.invalid" and section.fullmatch(target) and target not in found:
                pending.append(target)
    return found
