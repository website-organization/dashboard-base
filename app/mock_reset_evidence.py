from sqlalchemy import select

from app.database import database
from app.models import WebsiteBuild


def build_reset_evidence(customer_id):
    records = database.session.scalars(select(WebsiteBuild).where(WebsiteBuild.customer_id == customer_id).order_by(WebsiteBuild.id)).all()
    names = {
        "stage",
        "repair_round",
        "checks",
        "feedback",
        "validation_error",
        "generated_at",
        "fast_publication",
        "validated_release",
        "source_tree",
    }
    return [
        {
            "build_id": record.id,
            "status": record.status,
            "commit": record.commit_sha,
            **{key: value for key, value in (record.review or {}).items() if key in names},
            **(
                {"recovery": {key: value for key, value in record.review["recovery"].items() if key != "token"}}
                if (record.review or {}).get("recovery")
                else {}
            ),
        }
        for record in records
    ]
