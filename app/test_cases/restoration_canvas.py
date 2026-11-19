from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from flask import Flask
from PIL import Image

from app.image_restoration import restore_source_image
from app.media_process import MediaUnavailable
from app.restoration_canvas import restored_canvas


def png(image):
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


class RestorationCanvasCases(TestCase):
    def originals(self):
        source = Image.new("RGB", (200, 20), (0, 70, 130))
        source.paste((130, 70, 0), (100, 0, 200, 20))
        band = source.resize((1200, 120), Image.Resampling.NEAREST)
        canvas = Image.new("RGB", (1200, 600), "white")
        canvas.paste(band, (0, 240))
        return source, band, canvas

    def test_canvas_normalization_removes_only_new_uniform_opposite_padding_without_resizing_image_content(self):
        source, band, canvas = self.originals()
        result = restored_canvas(png(source), png(canvas))
        with Image.open(BytesIO(result)) as image:
            self.assertEqual(image.size, band.size)
            self.assertEqual(image.convert("RGB").tobytes(), band.tobytes())
        rotated = restored_canvas(png(source.rotate(90, expand=True)), png(canvas.rotate(90, expand=True)))
        with Image.open(BytesIO(rotated)) as image:
            self.assertEqual(image.size, (120, 1200))

    def test_canvas_normalization_rejects_original_blank_edges_transparency_nonuniform_padding_and_wrong_content_aspect(self):
        source, _, canvas = self.originals()
        self.assertIsNone(restored_canvas(None, png(canvas)))
        blank_edges = source.copy()
        blank_edges.paste("white", (0, 0, 200, 1))
        self.assertIsNone(restored_canvas(png(blank_edges), png(canvas)))
        transparent = source.convert("RGBA")
        transparent.putpixel((0, 0), (0, 0, 0, 0))
        self.assertIsNone(restored_canvas(png(transparent), png(canvas)))
        changed = canvas.copy()
        changed.putpixel((0, 0), (255, 0, 0))
        self.assertIsNone(restored_canvas(png(source), png(changed)))
        self.assertIsNone(restored_canvas(png(source), png(Image.new("RGB", (1200, 600), "white"))))
        self.assertIsNone(restored_canvas(png(Image.new("RGB", (200, 100), "blue")), png(canvas)))

    def test_geometry_rejections_retry_once_but_never_skip_independent_visual_verification(self):
        source, band, _ = self.originals()
        original = png(source)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "generated_images" / ("a" * 36)
            folder.mkdir(parents=True)
            path = folder / ("exec-" + "b" * 36 + ".png")
            application = Flask(__name__)
            application.config["CODEX_HOME"] = str(root)
            requests = []

            def generate(images, prompt, schema, generate=False):
                requests.append(prompt)
                Image.new("RGB", (1024, 1024), "blue").save(path) if len(requests) == 1 else band.save(path)
                return {"image_path": str(path), "image_generated": True}

            with application.app_context(), patch("app.image_restoration.image_quality_call", side_effect=generate):
                with patch("app.image_restoration.compare_restoration", return_value=True) as compare:
                    self.assertEqual(restore_source_image(original, source.size), path.read_bytes())
                    self.assertEqual(len(requests), 2)
                    self.assertIn("invalid dimensions or aspect ratio", requests[1])
                    compare.assert_called_once_with(original, path.read_bytes(), portrait=False)
                with patch("app.image_restoration.compare_restoration", return_value=False) as compare, self.assertRaises(MediaUnavailable):
                    restore_source_image(original, source.size)
                self.assertEqual(compare.call_count, 2)
