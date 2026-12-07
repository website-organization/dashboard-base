import time
from io import BytesIO
from unittest import TestCase
from urllib.parse import quote

from PIL import Image

from app.mobile_browser import MobileBrowser


class MobileButtonInputCases(TestCase):
    def test_tapping_visible_button_at_different_page_scales(self):
        for scale in [None, 1, 0.7, 1.5]:
            with self.subTest(scale=scale):
                self.check_button(scale)

    def check_button(self, scale):
        meta = f'<meta name="viewport" content="width=device-width, initial-scale={scale}">' if scale else ""
        html = (
            meta
            + "<style>body{background:#a00}button{position:absolute;left:40vw;top:30vh;width:12vw;height:8vh;background:blue}</style>"
            + "<button onclick=\"document.body.style.background='lime'\">Menü</button>"
        )
        browser = MobileBrowser("data:text/html," + quote(html), None)
        try:
            with browser.updated:
                self.assertTrue(browser.updated.wait_for(lambda: browser.frame or browser.closed, timeout=10))
                frame = browser.frame
            self.assertIsNotNone(frame)
            with Image.open(BytesIO(frame)) as image:
                self.assertEqual(image.size, (1082, 2203))
                bounds = image.getchannel("B").point(lambda value: 255 if value > 180 else 0).getbbox()
                self.assertIsNotNone(bounds)
                left, top, right, bottom = bounds
                x = (left + right) * 412 / (2 * image.width)
                y = (top + bottom) * 839 / (2 * image.height)
            browser.send([{"type": "down", "x": x, "y": y}, {"type": "up"}])
            deadline = time.monotonic() + 5
            while True:
                with browser.updated:
                    changed = browser.updated.wait_for(lambda frame=frame: browser.frame is not frame or browser.closed, deadline - time.monotonic())
                    self.assertTrue(changed and not browser.closed, "Sichtbarer Button reagierte nicht auf den Tipp")
                    frame = browser.frame
                with Image.open(BytesIO(frame)) as image:
                    if image.getpixel((4, 4))[1] > 200:
                        break
                self.assertLess(time.monotonic(), deadline)
        finally:
            browser.close()
