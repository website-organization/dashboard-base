from copy import deepcopy

from app.build_artifact_records import persist_artifact_record, save_artifact_record
from app.database import database
from app.models import WebsiteBuild
from app.rebuild_generation_plan import rebuild_generation_plan
from app.rebuild_plan_storage import rebuild_record, validated_rebuild_record
from app.source_function_inventory import inventory_digest
from app.source_function_tours import source_function_tours
from app.source_panorama_localization import approved_panorama_loading, panorama_loading_localizations
from app.test_cases import panorama_loading as loading_cases
from integration.fixtures import approved_customer
from integration.rebuild_plan_fixture import rebuild_proposal
from integration.support import IntegrationCase


class PanoramaLocalizationCases(IntegrationCase):
    def setUp(self):
        super().setUp()
        context = self.application.app_context()
        context.push()
        self.addCleanup(context.pop)
        self.review, self.function_plan, self.page, _, _ = loading_cases.PanoramaLoadingCases().fixture()
        self.source = self.review["source"]
        self.source["pages"][0]["language"] = "de-DE"
        self.localization = panorama_loading_localizations(self.source, 0)[0]

    def test_original_language_and_unambiguous_site_language_drive_the_label_without_changing_original_scripts(self):
        before = deepcopy(self.source)
        self.assertEqual(self.localization["label"], "Rundgang wird geladen")
        self.assertEqual(self.localization["language_sources"], [0])
        self.source["pages"][0].pop("language")
        self.source["pages"].append({"language": "de", "scripts": []})
        inherited = panorama_loading_localizations(self.source, 0)[0]
        self.assertEqual(inherited["language_sources"], [1])
        self.assertEqual(inherited["label"], self.localization["label"])
        self.source["pages"].append({"language": "fr", "scripts": []})
        self.assertEqual(panorama_loading_localizations(self.source, 0), [])
        self.source["pages"][0]["language"] = "it"
        self.assertEqual(panorama_loading_localizations(self.source, 0), [])
        self.assertEqual(self.source["pages"][0]["scripts"], before["pages"][0]["scripts"])

    def ready_record(self):
        identifier = self.localization["id"]
        context = {
            "page_index": 0,
            "groups": [{"kind": "PANORAMA", "items": [{"id": "own-tour", "kind": "PANORAMA", "source": {}, "origins": []}]}],
            "capabilities": [{"id": identifier, "kind": "PANORAMA", "source": {}}],
            "available_methods": ["SHARED_PANORAMA"],
            "missing_source_information": {},
            "panorama_loading_localizations": [self.localization],
        }
        proposal = rebuild_proposal(context)
        proposal["capabilities"][0].update(method="SHARED_PANORAMA", implementation="Fortschritt mit „Rundgang wird geladen“ anzeigen.")
        return context, proposal, rebuild_record(proposal, context)

    def test_native_plan_review_binds_the_explicit_own_label_and_rejects_a_missing_or_changed_localization(self):
        context, proposal, record = self.ready_record()
        self.assertEqual(record["status"], "PLANNED")
        self.assertEqual(record["panorama_loading_localizations"], [self.localization])
        self.assertEqual(validated_rebuild_record(record, context), record)
        proposal["capabilities"][0]["implementation"] = "Beliebige selbst gewählte Beschriftung"
        with self.assertRaisesRegex(ValueError, "Ladeanzeige"):
            rebuild_record(proposal, context)
        changed = deepcopy(context)
        changed["panorama_loading_localizations"][0]["label"] = "Andere Beschriftung"
        with self.assertRaises(ValueError):
            validated_rebuild_record(record, changed)

    def test_only_the_actual_own_ready_database_record_authorizes_a_localized_browser_contract(self):
        approved_customer(1)
        build = database.session.query(WebsiteBuild).one()
        _, _, record = self.ready_record()
        row = save_artifact_record(
            "plans", build_id=build.id, page_index=0, input_sha256=record["input_sha256"], record=record, record_sha256=inventory_digest(record)
        )
        persist_artifact_record(row)
        database.session.commit()
        self.review["rebuild_plan"] = {
            "status": "APPROVED",
            "build_id": build.id,
            "source_sha256": inventory_digest(self.source),
            "pages": {"0": {"input_sha256": row.input_sha256, "record_sha256": row.record_sha256}},
        }
        original = self.localization["original"]
        self.assertEqual(approved_panorama_loading(original, self.localization, None), original)
        self.assertEqual(approved_panorama_loading(original, self.localization, {"plan": record["plan"]}), original)
        approved = rebuild_generation_plan(self.review, 0)
        contract = approved_panorama_loading(original, self.localization, approved)
        self.assertEqual(source_function_tours(self.review, self.function_plan, self.page)[0]["loading"], contract)
        self.assertEqual((contract["policy"], contract["label"], contract["original_label"]), (2, "Rundgang wird geladen", "Loading..."))
        self.assertEqual(contract["script_sha256"], original["script_sha256"])
        foreign = deepcopy(self.localization)
        foreign["source_page"] = 1
        with self.assertRaises(ValueError):
            approved_panorama_loading(original, foreign, approved)
        row.record = {**row.record, "status": "PROPOSED"}
        persist_artifact_record(row)
        row.record_sha256 = inventory_digest(row.record)
        persist_artifact_record(row)
        self.review["rebuild_plan"]["pages"]["0"]["record_sha256"] = row.record_sha256
        database.session.commit()
        with self.assertRaises(ValueError):
            rebuild_generation_plan(self.review, 0)
