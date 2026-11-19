import copy
import hashlib
import json
from html import escape
from unittest.mock import patch

from app.source_capture_archive import capture_source_response
from app.source_crawl import collect_source
from app.test_cases.source_fixtures import source_page

map_url = "https://umap.openstreetmap.fr/de/map/agency-map_12345?editMode=disabled&zoomControl=true"
layer_id = "48ed03a7-8634-4c4d-89a7-12de9905deec"
layer_url = "https://umap.openstreetmap.fr/de/datalayer/12345/" + layer_id + "/"


def umap_documents():
    configuration = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [12, 50]},
        "properties": {
            "id": 12345,
            "name": "Original agencies",
            "urls": {"datalayer_view": "/de/datalayer/{map_id}/{pk}/"},
            "datalayers": [{"id": layer_id, "properties": {"name": "Agencies", "remoteData": {}}}],
        },
    }
    layer = {
        "type": "FeatureCollection",
        "_umap_options": {"popupShape": "Panel"},
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [12, 50]},
                "properties": {"name": "<b>Original agency</b>", "description": "Original address, phone and email"},
            }
        ],
    }
    html = '<script id="map-settings" data-settings="' + escape(json.dumps(configuration), quote=True) + '"></script>'
    return {map_url: html.encode(), layer_url: json.dumps(layer).encode()}


def collect_umap_fixture(documents=None):
    url = "https://own-source.example.invalid/"
    html = (
        '<html lang="de"><title>Agencies</title><body><p>Agencies</p><iframe src="'
        + escape(map_url + "#3/50/12", quote=True)
        + '"></iframe></body></html>'
    )
    page = {**source_page(html, url), "document_sha256": hashlib.sha256(html.encode()).hexdigest()}
    documents, calls = umap_documents() if documents is None else documents, []

    def read(address, **options):
        content = documents[address]
        calls.append(address)
        capture_source_response(address, address, "text/html; charset=utf-8", content)
        return address, "text/html; charset=utf-8", content

    capture_source_response(url, url, "text/html", html.encode())
    with patch("app.source_crawl.source_document", return_value=copy.deepcopy(page)), patch("app.source_umap_capture.fetch_public", side_effect=read):
        result = collect_source(url)
    return result, documents, calls
