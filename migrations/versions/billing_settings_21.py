import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "billing_settings_21"
down_revision = "offer_settings_20"
branch_labels = None
depends_on = None


def upgrade():
    table = op.create_table(
        "billing_settings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("profile", postgresql.JSONB(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("id = 1", name="billing_settings_singleton"),
        sa.CheckConstraint("version > 0", name="billing_settings_version_positive"),
    )
    profile = {
        "company_name": "Felix Seidl",
        "street_name": "Palmstraße",
        "house_number": "8",
        "postal_code": "09130",
        "city": "Chemnitz",
        "country_code": "DE",
        "country_name": "Deutschland",
        "email": "bievjucs.websites@gmail.com",
        "tax_id": "blabla",
        "iban": "blabla",
        "bic": "blabla",
        "tax_rate": "19.00",
        "tax_exemption": "",
        "tax_included": True,
    }
    op.bulk_insert(table, [{"id": 1, "version": 1, "profile": profile}])
    op.execute(
        sa.text(
            "WITH originals AS (SELECT o.id,o.invoice_amount,o.setup_amount,o.annual_amount,"
            "COALESCE(i.snapshot->>'tax_rate','19.00') AS rate,"
            "COALESCE(i.snapshot->'seller'->>'tax_exemption','') AS exemption,i.snapshot->>'net_amount' AS invoiced_net "
            "FROM customer_orders o LEFT JOIN invoices i ON i.customer_id=o.customer_id "
            "WHERE NOT COALESCE(o.offer_settings,'{}'::jsonb) ? 'tax_rate'), frozen AS (SELECT *,"
            "COALESCE(invoiced_net,round(invoice_amount/(1+rate::numeric/100),2)::text) AS net_amount FROM originals) "
            "UPDATE customer_orders o SET offer_settings=COALESCE(o.offer_settings,'{}'::jsonb)||jsonb_build_object("
            "'tax_rate',f.rate,'tax_included',true,'tax_exemption',f.exemption,'net_amount',f.net_amount,"
            "'tax_amount',(o.invoice_amount-f.net_amount::numeric)::text,"
            "'setup_amount',o.setup_amount::text,'annual_amount',o.annual_amount::text,"
            "'entered_setup_amount',o.setup_amount::text,'entered_annual_amount',o.annual_amount::text) FROM frozen f WHERE o.id=f.id"
        )
    )


def downgrade():
    op.drop_table("billing_settings")
