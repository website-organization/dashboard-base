from io import BytesIO
from unittest.mock import patch

from PIL import Image, ImageDraw

from app.agent_context import AgentRequestError
from app.database import database
from app.media_process import MediaUnavailable
from app.models import Target, WebsiteImageQuality
from app.source_image_information import source_image_information, source_information_policy
from integration.media_cache_fixtures import MediaCacheCase


class ActualSourceImageInformationCases(MediaCacheCase):
    def prepare(self):
        image = Image.new("RGB", (128, 64), "white")
        ImageDraw.Draw(image).text((4, 4), "Kontakt 0123", fill="black")
        output = BytesIO()
        image.save(output, format="PNG")
        self.asset = self.cache(content=output.getvalue())
        self.requested = {self.url}
        self.answer = {"images": {self.asset.source_sha256: {"kind": "TEXT_GRAPHIC", "texts": ["Kontakt 0123"], "uncertain": False}}}

    def test_original_image_facts_are_independently_read_once_and_reused_only_for_the_exact_original(self):
        self.prepare()
        with patch("app.source_image_information.image_quality_call", return_value=self.answer) as audit:
            first = source_image_information(self.progress, [self.asset], self.requested, {})
        self.assertEqual(audit.call_args.args[0], [self.asset.content])
        self.assertEqual(first[self.url]["texts"], ["Kontakt 0123"])
        self.assertEqual(database.session.query(WebsiteImageQuality).one().policy, source_information_policy)
        with patch("app.source_image_information.image_quality_call") as audit:
            self.assertEqual(source_image_information(self.progress, [self.asset], self.requested, {}), first)
        audit.assert_not_called()
        self.asset.content = b"Changed original bytes"
        database.session.commit()
        with self.assertRaises(MediaUnavailable):
            source_image_information(self.progress, [self.asset], self.requested, {})

    def test_uncertain_original_information_never_becomes_complete_and_revocation_prevents_accepting_new_facts(self):
        self.prepare()
        self.answer["images"][self.asset.source_sha256]["uncertain"] = True
        with patch("app.source_image_information.image_quality_call", return_value=self.answer), self.assertRaises(MediaUnavailable):
            source_image_information(self.progress, [self.asset], self.requested, {})
        self.assertTrue(database.session.query(WebsiteImageQuality).one().assessment["uncertain"])
        database.session.query(WebsiteImageQuality).delete()
        database.session.commit()
        self.answer["images"][self.asset.source_sha256]["uncertain"] = False

        def revoked(*arguments):
            database.session.get(Target, self.customer.target_id).email_approved = False
            database.session.commit()
            return self.answer

        with patch("app.source_image_information.image_quality_call", side_effect=revoked), self.assertRaises(AgentRequestError):
            source_image_information(self.progress, [self.asset], self.requested, {})
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 0)
