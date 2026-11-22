from collections import defaultdict
from functools import lru_cache
from urllib.parse import urldefrag, urljoin, urlsplit

from tinycss2 import parse_stylesheet, serialize

from app.media_css import css_resources


@lru_cache(maxsize=16)
def stylesheet_asset_rules(text):
    indexed = []
    for rule in parse_stylesheet(text, skip_comments=True, skip_whitespace=True):
        if rule.type == "error":
            continue
        css = serialize([rule])
        if "url(" not in css.lower() and "image-set(" not in css.lower() and getattr(rule, "lower_at_keyword", None) != "import":
            continue
        try:
            addresses = css_resources(css)
        except ValueError:
            continue
        if addresses:
            selector = serialize(rule.prelude).strip()
            keyword = getattr(rule, "at_keyword", None)
            indexed.append((rule.source_line, rule.source_column, f"@{keyword} {selector}" if keyword else selector, tuple(addresses)))
    return indexed


def stylesheet_asset_destinations(materials, urls):
    files, rules, by_url = [], [], defaultdict(list)
    for stylesheet in materials.get("original_resource_texts", []):
        if stylesheet["content_type"].partition(";")[0].strip().lower() != "text/css":
            continue
        address = stylesheet["final_url"]
        file = len(files)
        for line, column, selector, references in stylesheet_asset_rules(stylesheet["text"]):
            matches = {
                full_url
                for url, _ in references
                if (full_url := urldefrag(urljoin(address, url))[0]) in urls and urlsplit(full_url).scheme in {"http", "https"}
            }
            if matches:
                index = len(rules)
                rules.append([file, line, column, selector])
                for url in matches:
                    by_url[url].append(index)
        if rules and rules[-1][0] == file:
            files.append([address, stylesheet["sha256"]])
    return by_url, files, rules
