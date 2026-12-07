from urllib.parse import urldefrag

from app.source_embeds import embedded_document_addresses


def capture_dependencies(pages, selected):
    addresses = {urldefrag(page["url"])[0]: index for index, page in enumerate(pages)}
    included = set(selected)
    pending = list(selected)
    while pending:
        index = pending.pop()
        for address in embedded_document_addresses(pages[index]):
            target = addresses.get(address)
            if target is not None and target not in included:
                included.add(target)
                pending.append(target)
    return sorted(included - set(selected))
