import base64
from datetime import UTC, datetime, timedelta
from io import BytesIO

from PIL import Image

from app.admin_lead_labels import lead_checks


def lead_proof_fixture():
    state = {"task_id": "a" * 32, "expires_at": (datetime.now(UTC) + timedelta(seconds=120)).isoformat()}
    images = []
    for name in ["lead-desktop", "lead-mobile", "lead-admin"]:
        output = BytesIO()
        Image.new("RGB", (320 if name == "lead-mobile" else 1440, 600)).save(output, format="JPEG")
        images.append({"name": name, "content": base64.b64encode(output.getvalue()).decode()})
    value = {
        "id": state["task_id"],
        "jobId": 23,
        "status": "PASSED",
        "checkedAt": datetime.now(UTC).isoformat(),
        "checks": list(lead_checks),
        "images": images,
        "error": None,
        "steps": [{"id": identifier, "status": "PASSED", "duration_ms": index} for index, identifier in enumerate(lead_checks)],
    }
    return value, state
