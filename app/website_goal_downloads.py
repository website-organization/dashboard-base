from urllib.parse import urldefrag

from app.function_download_filename import binary_download_filename
from app.source_download_urls import source_download_control


def implementation_download_materials(source, records):
    prepared = []
    for record in records:
        if record.get("kind") != "FILE":
            prepared.append(record)
            continue
        links = []
        for index, page in enumerate(source["pages"]):
            for element in page.get("interactive_elements", []):
                if not source_download_control(element):
                    continue
                address = urldefrag(element.get("attributes", {}).get("href", ""))[0]
                if address == record["url"]:
                    links.append(
                        {
                            "source_page": index,
                            "source_element_id": element.get("id"),
                            "filename": binary_download_filename(record, element, page["url"]),
                        }
                    )
        names = {link["filename"] for link in links}
        filename = next(iter(names)) if len(names) == 1 else None
        if not links:
            filename = binary_download_filename(record, {}, record["final_url"])
        prepared.append({**record, "download_filename": filename, "download_links": links})
    return prepared
