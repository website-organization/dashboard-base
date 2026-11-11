import struct
import zlib
from io import BytesIO

from app.database import database
from app.models import Job, PortalRequest, PortalUpload, UpdateRequest
from integration.fixtures import approved_customer
from integration.portal_updates import image_content
from integration.support import IntegrationCase


class ActualPortalImageFailureCases(IntegrationCase):
    def test_oversized_header_and_truncated_pixels_reject_before_order_creation(self):
        customer = approved_customer(1)
        self.client.get("/portal/login")
        with self.client.session_transaction() as session:
            csrf = session["portal_csrf"]
        self.assertEqual(self.client.post("/portal/login", data={"customer_code": customer.access_code, "csrf_token": csrf}).status_code, 303)
        with self.client.session_transaction() as session:
            csrf = session["portal_csrf"]
        for width, height in [(20000, 20000), (6000, 7000), (10, 10)]:
            with self.subTest(width=width, height=height):
                content = bytearray(image_content())
                content[16:24] = struct.pack(">II", width, height)
                content[29:33] = struct.pack(">I", zlib.crc32(content[12:29]))
                data = {"csrf_token": csrf, "prompt": "Own image", "request_key": "a" * 32, "attachments": (BytesIO(content), "own.png", "image/png")}
                self.assertEqual(self.client.post("/portal/updates", data=data).status_code, 400)
                database.session.rollback()
                for model in [PortalRequest, PortalUpload, UpdateRequest, Job]:
                    self.assertEqual(database.session.query(model).count(), 0)
