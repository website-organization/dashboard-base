from app.source_crawl import source_document
from app.source_http import SourceHttpError, SourceNotHtml, SourceUnavailable
from app.source_reader import SourceReader
from app.source_unavailable_page import unavailable_page_result


def single_page_result(value):
    if isinstance(value, dict) and set(value) == {"source_url", "pages", "non_html"}:
        return isinstance(value["source_url"], str) and value["pages"] == [] and value["non_html"] is True
    return (
        isinstance(value, dict)
        and set(value) == {"source_url", "pages", "unavailable_pages"}
        and isinstance(value["source_url"], str)
        and value["pages"] == []
        and isinstance(value["unavailable_pages"], list)
        and len(value["unavailable_pages"]) == 1
        and unavailable_page_result(value["unavailable_pages"][0])
        and value["unavailable_pages"][0]["url"] == value["source_url"]
    )


def collect_single_page(url):
    try:
        with SourceReader(source_document, float("inf"), False, enrich=True) as reader:
            page = reader.read(url)
    except SourceHttpError as error:
        entry = {"url": url, "status": error.status}
        if error.status not in {404, 410}:
            entry["reason"] = str(error)[:2000]
        return {"source_url": url, "pages": [], "unavailable_pages": [entry]}
    except SourceNotHtml:
        return {"source_url": url, "pages": [], "non_html": True}
    except SourceUnavailable as error:
        entry = {"url": url, "status": None, "reason": str(error)[:2000]}
        return {"source_url": url, "pages": [], "unavailable_pages": [entry]}
    page["aliases"] = sorted({url, page["url"]})
    return {"source_url": page["url"], "pages": [page], "capture_pending": []}
