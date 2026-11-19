from urllib.parse import urldefrag

from app.download_filename import native_response_filename
from app.function_download_filename import binary_download_filename
from app.source_download_urls import source_download_control, source_download_urls


def generation_downloads(state, pages=None):
    selected = state["source"]["pages"] if pages is None else pages
    urls = set(source_download_urls({"pages": selected}))
    pages_by_url, result = {page["url"] for page in selected}, []
    for record in state.get("source_downloads", []):
        if record["url"] not in urls:
            continue
        if record.get("kind") != "FILE":
            result.append(record)
            continue
        names = []
        for page_index, page in enumerate(state["source"]["pages"]):
            if page["url"] not in pages_by_url:
                continue
            for index, element in enumerate(page.get("interactive_elements", [])):
                if source_download_control(element) and urldefrag(element["attributes"]["href"])[0] == record["url"]:
                    filename = binary_download_filename(record, element, page["url"])
                    names.append({"id": f"p{page_index}:control{index}", "source_page": page_index, "filename": filename})
        unique = {entry["filename"] for entry in names}
        filename = next(iter(unique)) if len(unique) == 1 else native_response_filename(record.get("filename"))
        result.append({**record, "filename": filename, "response_filename": record.get("filename"), "download_names": names})
    return result
