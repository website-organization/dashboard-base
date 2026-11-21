from app.source_catalog_display import catalog_display_positions, catalog_image_bounds
from app.source_catalog_preparation import prepare_catalog_bindings
from integration.source_catalog_fixture import CatalogIntegrationCase


class CatalogOriginalBoundsCases(CatalogIntegrationCase):
    def test_same_image_uses_the_measured_category_product_and_viewport(self):
        positions, placements = [], []
        for index, viewport, width in [(0, 390, 80), (1, 390, 150), (0, 1440, 200), (1, 1440, 180)]:
            identifier = f"media-{width}"
            view = f"catalog-view-{viewport}"
            media = {"url": "https://example.invalid/product.jpg", "width": width, "height": 60}
            origin = {"field": "media", "state": view, "position": index, "control": "catalog-en-1", "page": 2, "width": viewport}
            positions.append({"id": identifier, "kind": "RENDERED_MEDIA", "source": media, "origins": [origin]})
            placements.append({"page": 2, "viewport": viewport, "width": width, "height": 60, "position": identifier, "state": view})
        measured = catalog_display_positions({"items": positions})
        asset = {"sha256": "a" * 64, "original_display": {"content_sha256": "a" * 64, "placements": placements}}
        args = asset, 2, {"id": "catalog-en-1"}
        url = "https://example.invalid/product.jpg"
        self.assertEqual(catalog_image_bounds(*args, 0, url, measured), {"maxWidth": 200, "maxHeight": 60, "mobileSize": [80, 60]})
        self.assertEqual(catalog_image_bounds(*args, 1, url, measured), {"maxWidth": 180, "maxHeight": 60, "mobileSize": [150, 60]})
        with self.assertRaisesRegex(ValueError, "Produktposition"):
            catalog_image_bounds(*args, 2, url, measured)
        with self.assertRaisesRegex(ValueError, "Bildadresse"):
            catalog_image_bounds(*args, 0, "https://example.invalid/other.jpg", measured)

    def test_product_modules_keep_original_display_caps_and_reject_another_original_page(self):
        entry = self.library[0]
        entry.update(
            quality="ORIGINAL_SIZE",
            original_display={"policy": 1, "placements": [{"page": 0, "viewport": 1440, "width": 2, "height": 2}]},
        )
        self.progress.state["media_library"] = self.library
        prepare_catalog_bindings(self.progress, self.workspace)
        modules = [path.read_text() for path in self.workspace.site.rglob("product-*.ts")]
        self.assertEqual(len(modules), 1)
        self.assertIn("maxWidth: 2,", modules[0])
        self.assertIn("maxHeight: 2,", modules[0])
        entry["original_display"]["placements"][0]["page"] = 1
        with self.assertRaisesRegex(ValueError, "Quellseite"):
            prepare_catalog_bindings(self.progress, self.workspace)
