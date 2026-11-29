from importlib import import_module

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "build_artifacts_49"
down_revision = ("build_status_48", "image_quality_43")
branch_labels = None
depends_on = None

business_fields = {
    "stage",
    "commit_sha",
    "source_tree",
    "repository_source_tree",
    "expected_repository_tree",
    "pushed_at",
    "source_function_policy",
    "form_backend_id",
    "form_backend_source_build",
    "manual_approval",
}


def upgrade():
    connection = op.get_bind()
    builds = sa.table("website_builds", sa.column("id", sa.Integer), sa.column("review", JSONB))
    rows = connection.execute(sa.select(builds).execution_options(yield_per=100))
    for row in rows.mappings():
        state = row["review"]
        if not isinstance(state, dict):
            continue
        summary = {name: state[name] for name in business_fields if name in state}
        summary["checks"] = {name: value for name, value in state.get("checks", {}).items() if isinstance(value, str)}
        functions, planning = state.get("source_functions", {}), state.get("function_planning", {})
        summary["source_functions"] = {"status": functions.get("status")}
        summary["source_functions_verified"] = bool(
            functions.get("status") == "PASSED"
            and functions.get("source_tree") == state.get("source_tree")
            and functions.get("source_sha256")
            and functions["source_sha256"] == planning.get("source_sha256")
        )
        if state.get("source", {}).get("source_url"):
            summary["source"] = {"source_url": state["source"]["source_url"]}
        connection.execute(builds.update().where(builds.c.id == row["id"]).values(review=summary))
    for name in ("website_rebuild_plans", "website_original_catalogues", "website_original_views", "website_source_resources"):
        op.drop_table(name)


def downgrade():
    for name in ("source_resources_43", "original_views_44", "original_catalogues_45", "rebuild_plans_46"):
        import_module("migrations.versions." + name).upgrade()
