from copy import deepcopy
from io import BytesIO
from threading import Barrier, Lock

from PIL import Image
from sqlalchemy import select

from app.build_artifact_files import write_artifact_file
from app.build_artifact_layout import build_artifact_directory
from app.database import database
from app.models import Job, UpdateRequest, WebsiteBuild
from app.website_pipeline_state import initial_pipeline
from integration.admin_change_phase_boundaries import AdminPhaseBoundaries
from integration.inventory_fixtures import InventoryCase


class AdminPhaseProgress:
    def __init__(self, build, brief):
        self.build_id, self.brief, self.state = build.id, brief, deepcopy(build.review)

    def verify(self):
        return None

    def save(self, stage, **values):
        self.state = {**self.state, **deepcopy(values), "stage": stage}
        database.session.get(WebsiteBuild, self.build_id).review = self.state
        database.session.commit()


class AdminChangePhaseCase(AdminPhaseBoundaries, InventoryCase):
    def setUp(self):
        super().setUp()
        self.owner = self.customer(1, ordered=False)
        base = database.session.scalar(select(WebsiteBuild).where(WebsiteBuild.customer_id == self.owner.id))
        self.site = build_artifact_directory(base.id) / "website-code"
        self.site.mkdir(mode=0o700)
        for name, value in (
            ("package.json", '{"name":"own-phase-fixture"}'),
            ("first.css", "h1 { color: blue; }\n"),
            ("second.css", "p { color: blue; }\n"),
        ):
            write_artifact_file(self.site / name, value.encode())
        image = BytesIO()
        Image.new("RGB", (40, 30), "navy").save(image, format="PNG")
        self.original = image.getvalue()
        write_artifact_file(self.site / "original.png", self.original)
        request = UpdateRequest(customer_id=self.owner.id, message_id="own-six-phase-change", content="Improve the two areas")
        database.session.add(request)
        database.session.flush()
        self.build = WebsiteBuild(customer_id=self.owner.id, update_request_id=request.id, status="FAILED")
        database.session.add(self.build)
        database.session.flush()
        self.job = Job(
            kind="UPDATE", deduplication_key="own-six-phase", status="FAILED", payload={"update_request_id": request.id, "admin_change": True}
        )
        database.session.add(self.job)
        database.session.commit()
        self.build.review = {
            "stage": "PENDING",
            "independent_website": True,
            "pipeline": initial_pipeline(8),
            "admin_change": {},
            "phase_results": {},
        }
        database.session.commit()
        self.progress = AdminPhaseProgress(self.build, {"slug": self.owner.slug, "requested_changes": request.content})
        self.design = {
            "summary": "Two coherent improvements",
            "existing_style": "Use existing blue text and spacing",
            "changes": [],
            "media_direction": "Use local originals and prepared assets",
            "self_review": ["Keep text readable on mobile and desktop; avoid unrelated changes"],
        }
        self.plan = {"summary": "Implement the design", "goals": [], "media_goals": [], "checks": []}
        for index, name in enumerate(("first", "second")):
            self.plan["media_goals"].append(
                {
                    "id": name,
                    "title": name,
                    "prompt": "Prepare " + name,
                    "source": "original.png" if index == 0 else None,
                    "target": name + ".webp",
                    "format": "WEBP",
                    "aspect_ratio": "4:3",
                    "acceptance": ["Preserve meaningful image content"],
                }
            )
            self.plan["goals"].append(
                {
                    "id": name,
                    "title": name,
                    "prompt": "Apply the design and prepared medium",
                    "files": [name + ".css"],
                    "depends_on": [],
                    "acceptance": ["Use prepared media"],
                    "media_ids": [name],
                }
            )
            self.plan["checks"].append(
                {"id": name, "title": name, "kind": "TECHNICAL", "path": name + ".css", "task_ids": [name], "check": "Correct scope"}
            )
        self.seen, self.active, self.maximum = [], {"media": 0, "code": 0}, {"media": 0, "code": 0}
        self.synchronization = Lock()
        self.barriers = {name: Barrier(2) for name in ("media", "code")}
