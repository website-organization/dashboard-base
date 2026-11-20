from unittest import TestCase

from app.agent_errors import CodexExecutionError
from app.image_quality_protocol import decisions, kinds, quality_result, quality_schema


class ImageQualitySchemaCases(TestCase):
    def test_native_output_schema_rejects_every_decision_kind_pair_rejected_by_the_safety_contract(self):
        digest = "a" * 64
        branches = quality_schema([digest])["properties"]["images"]["properties"][digest]["anyOf"]
        allowed = {
            (kind, decision)
            for branch in branches
            for kind in branch["properties"]["kind"]["enum"]
            for decision in branch["properties"]["decision"]["enum"]
        }
        for decision in decisions:
            for kind in kinds:
                value = {"images": {digest: {"decision": decision, "kind": kind}}}
                with self.subTest(decision=decision, kind=kind):
                    try:
                        quality_result(value, [digest])
                    except CodexExecutionError:
                        self.assertNotIn((kind, decision), allowed)
                    else:
                        self.assertIn((kind, decision), allowed)
