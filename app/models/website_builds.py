from sqlalchemy import ForeignKey, String, UniqueConstraint, event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column

from app.build_artifact_state import build_state_summary, load_build_state, store_build_state
from app.database import database


class WebsiteBuild(database.Model):
    __tablename__ = "website_builds"
    __table_args__ = (UniqueConstraint("update_request_id", name="uq_website_build_update_request"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    status: Mapped[str] = mapped_column(String(64), default="PENDING")
    commit_sha: Mapped[str | None] = mapped_column(String(40))
    review_summary: Mapped[dict | None] = mapped_column("review", JSONB)
    update_request_id: Mapped[int | None] = mapped_column(ForeignKey("update_requests.id", name="fk_website_build_update_request"))

    @hybrid_property
    def review(self):
        if "_pending_review" in self.__dict__:
            return self._pending_review
        return load_build_state(self.id, self.review_summary) if self.id else self.review_summary

    @review.inplace.setter
    def set_review(self, value):
        self.save_review(value)

    def save_review(self, value, updated_fields=None):
        if self.id:
            store_build_state(self.id, value, updated_fields)
        else:
            self._pending_review = value
        self.review_summary = build_state_summary(value)

    @review.inplace.expression
    @classmethod
    def review_expression(cls):
        return cls.review_summary


@event.listens_for(WebsiteBuild, "after_insert")
def store_initial_build_state(mapper, connection, build):
    if "_pending_review" in build.__dict__:
        value = build.__dict__.pop("_pending_review")
        if value is not None:
            store_build_state(build.id, value)
