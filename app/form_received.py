import re
from datetime import UTC, datetime, timedelta

from itsdangerous import BadSignature

from app.form_proof_contract import validate_form_view
from app.pipeline_check_collection import collect_check, require_no_findings
from app.source_function_inventory import inventory_digest
from app.website_form_verification import form_verification_serializer


def attest_form_results(proof, current, contracts, review, checked_at, reused=None, *, publication=None):
    required = {entry["id"]: entry for entry in contracts}
    release = review.get("validated_release", {})
    publication = publication if publication is not None else {name: release.get(name) for name in ["commit", "sequence", "source_tree"]}
    expires = datetime.fromisoformat(current["expires_at"])
    nonces, findings = set(), []
    for view in proof["views"]:
        skipped = {entry["id"] for entry in (reused or {}).get(str(view["width"]), [])}
        own = {key: value for key, value in required.items() if value["case_id"] not in skipped}
        collect_check(
            "form_structure",
            "Website",
            lambda view=view, own=own: validate_form_view(view.get("forms", []), own, attested=False),
            findings,
        )
        for value in view.get("forms", []):

            def attest_form(value=value):
                contract = required[value["id"]]
                try:
                    receipt = form_verification_serializer().loads(value["receipt"])
                except BadSignature:
                    raise ValueError("Formularbestätigung besitzt keine gültige eigene Serversignatur") from None
                fields = {
                    "version",
                    "build_id",
                    "key",
                    "backend_version",
                    "source_sha256",
                    "task_id",
                    "payload_sha256",
                    "publication",
                    "nonce",
                    "fields_sha256",
                    "checked_at",
                }
                if not isinstance(receipt, dict) or set(receipt) != fields or type(receipt["version"]) is not int or receipt["version"] != 1:
                    raise ValueError("Signierte Formularbestätigung ist unvollständig")
                expected = {name: contract[name] for name in ["build_id", "key", "backend_version", "source_sha256"]}
                expected.update(task_id=current["id"], payload_sha256=current["payload_sha256"], publication=publication)
                expected["fields_sha256"] = inventory_digest(value["fields"])
                if any(receipt[name] != content for name, content in expected.items()):
                    raise ValueError("Formularbestätigung gehört zu anderen Eingaben, Quelle, Auftrag oder Veröffentlichung")
                nonce = receipt["nonce"]
                if not isinstance(nonce, str) or not re.fullmatch(r"[a-f0-9]{64}", nonce) or nonce in nonces:
                    raise ValueError("Formularbestätigung benötigt einen eigenen CAPTCHA-Durchlauf je Browseransicht")
                nonces.add(nonce)
                try:
                    submitted = datetime.fromisoformat(receipt["checked_at"])
                    now = datetime.now(UTC)
                    if submitted.tzinfo is None or not expires - timedelta(minutes=15) <= submitted <= min(checked_at, now) + timedelta(seconds=5):
                        raise ValueError("Formularbestätigung liegt außerhalb des eigenen Prüflaufs")
                except (ValueError, TypeError):
                    raise ValueError("Formularbestätigung besitzt keine gültige gebundene Ausführungszeit") from None
                value["comparison"] = {"policy": 1, "status": "PASSED", "fields_sha256": expected["fields_sha256"]}

            collect_check("form", str(value.get("id", "Website")), attest_form, findings)
    require_no_findings("forms", findings)
