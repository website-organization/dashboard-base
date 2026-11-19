import hashlib

contao_scheduler_sha256 = "a5b6b17e14ff7e46beae7efa90534dc24f0c540813b96ddf5bb28896397e0e0e"
contao_reference_root = "https://github.com/contao/core/blob/2a18c04d2045ad2486cb579d4e63ce6f0c52ad2c/"
function_evidence_version = hashlib.sha256(("1:" + contao_reference_root + contao_scheduler_sha256).encode()).hexdigest()


def source_function_evidence(page):
    result = []
    for capability in page["capabilities"]:
        source = capability.get("source", {})
        text = source.get("text")
        if capability["kind"] != "SCRIPT" or not isinstance(text, str):
            continue
        if hashlib.sha256(text.strip().encode()).hexdigest() != contao_scheduler_sha256:
            continue
        result.append(
            {
                "capability_id": capability["id"],
                "kind": "EXACT_VENDOR_SCHEDULER_TEMPLATE",
                "source_sha256": contao_scheduler_sha256,
                "template_reference": contao_reference_root + "system/modules/frontend/templates/fe_page.html5",
                "controller_reference": contao_reference_root + "cron.php",
                "browser_effect": (
                    "Reads the CMS scheduler timestamp and triggers cron.php without rendering its response or collecting visitor inputs."
                ),
                "configured_server_jobs": "UNKNOWN",
                "installed_cms_version": "UNKNOWN",
            }
        )
    return result
