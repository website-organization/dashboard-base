from copy import deepcopy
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
    def test_old_single_background_decorative_reading_is_not_reused_as_current_source_information(self):
        self.prepare()
        database.session.add(
            WebsiteImageQuality(
                customer_id=self.customer.id,
                source_sha256=self.asset.source_sha256,
                policy=1006,
                assessment={"kind": "DECORATIVE", "texts": [], "uncertain": False},
            )
        )
        database.session.commit()
        with patch("app.source_image_information.image_quality_call", return_value=self.answer) as audit:
            result = source_image_information(self.progress, [self.asset], self.requested, {})
        self.assertEqual(audit.call_count, 2)
        self.assertEqual(result[self.url]["texts"], ["Kontakt 0123"])
        self.assertIsNotNone(database.session.get(WebsiteImageQuality, (self.customer.id, self.asset.source_sha256, source_information_policy)))

    def prepare(self):
        image = Image.new("RGB", (128, 64), "white")
        ImageDraw.Draw(image).text((4, 4), "Kontakt 0123", fill="black")
        output = BytesIO()
        image.save(output, format="PNG")
        self.asset = self.cache(content=output.getvalue())
        self.requested = {self.url}
        self.answer = {"images": {self.asset.source_sha256: {"kind": "TEXT_GRAPHIC", "texts": ["Kontakt 0123"], "uncertain": False}}}

    def test_original_image_facts_require_two_agreeing_independent_readings_and_reuse_only_the_exact_original(self):
        self.prepare()
        with patch("app.source_image_information.image_quality_call", return_value=self.answer) as audit:
            first = source_image_information(self.progress, [self.asset], self.requested, {})
        self.assertEqual(audit.call_count, 2)
        self.assertNotEqual(audit.call_args_list[0].args[0], audit.call_args_list[1].args[0])
        for call, factor in zip(audit.call_args_list, [4, 6], strict=True):
            with Image.open(BytesIO(call.args[0][0])) as enlarged:
                self.assertEqual(enlarged.size, (128 * factor, 64 * factor))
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
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 0)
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

    def test_disagreeing_street_names_never_create_verified_source_information(self):
        self.prepare()
        correct = deepcopy(self.answer)
        wrong = deepcopy(self.answer)
        correct["images"][self.asset.source_sha256]["texts"] = ["Rathenaustr. 6 - 8"]
        wrong["images"][self.asset.source_sha256]["texts"] = ["Rathausstr. 6 - 8"]
        with (
            patch("app.source_image_information.image_quality_call", side_effect=[wrong, correct, wrong, correct]) as audit,
            self.assertRaises(MediaUnavailable),
        ):
            source_image_information(self.progress, [self.asset], self.requested, {})
        self.assertEqual(audit.call_count, 4)
        self.assertEqual(database.session.query(WebsiteImageQuality).count(), 0)
