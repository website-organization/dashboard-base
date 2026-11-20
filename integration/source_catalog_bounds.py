from app.source_catalog_preparation import prepare_catalog_bindings
from integration.source_catalog_fixture import CatalogIntegrationCase


class CatalogOriginalBoundsCases(CatalogIntegrationCase):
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
