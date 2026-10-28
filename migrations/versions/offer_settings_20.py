import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "offer_settings_20"
down_revision = "updates_19"
branch_labels = None
depends_on = None


def upgrade():
    table = op.create_table(
        "offer_settings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("setup_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("annual_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("service_scope", sa.Text(), nullable=False),
        sa.Column("duration", sa.Text(), nullable=False),
        sa.Column("payment_terms", sa.Text(), nullable=False),
        sa.Column("cancellation", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("id = 1", name="offer_settings_singleton"),
        sa.CheckConstraint("version > 0", name="offer_settings_version_positive"),
        sa.CheckConstraint("setup_amount >= 0 AND annual_amount >= 0 AND setup_amount + annual_amount > 0", name="offer_settings_prices_valid"),
    )
    op.bulk_insert(
        table,
        [
            {
                "id": 1,
                "version": 1,
                "setup_amount": "50.00",
                "annual_amount": "100.00",
                "service_scope": (
                    "Einmalige Einrichtung der freigegebenen responsiven statischen Website mit den vereinbarten Seiten und Inhalten. "
                    "Der Jahrespreis umfasst Hosting, HTTPS und technischen Betrieb. "
                    "Inhaltliche Änderungen erfolgen im vereinbarten Umfang auf Anfrage per E-Mail. "
                    "Neue Funktionen, zusätzliche Seiten und Domainregistrierungen sind nur nach gesonderter Vereinbarung enthalten."
                ),
                "duration": (
                    "Die Mindestlaufzeit beträgt zwölf Monate ab Produktivschaltung. "
                    "Anschließend läuft der Vertrag unbefristet weiter. Die Abrechnung des Betriebs erfolgt jährlich im Voraus."
                ),
                "payment_terms": (
                    "Einrichtung und erstes Betriebsjahr werden gemeinsam im Voraus berechnet. "
                    "Rechnungen sind innerhalb von 14 Kalendertagen nach Rechnungsdatum ohne Abzug per Überweisung zahlbar. "
                    "Verwenden Sie die auf der Rechnung genannten Zahlungsdaten und die Rechnungsnummer als Verwendungszweck. "
                    "Die Freischaltung erfolgt nach vollständigem Zahlungseingang und erfolgreicher DNS- und HTTPS-Prüfung."
                ),
                "cancellation": (
                    "Eine ordentliche Kündigung ist mit einem Monat Frist zum Ende der Mindestlaufzeit und danach jederzeit "
                    "mit einem Monat Frist möglich. Die Kündigung kann per E-Mail an bievjucs.websites@gmail.com erfolgen. "
                    "Nach Vertragsende nicht verbrauchte, vorausbezahlte Betriebsgebühren werden zeitanteilig erstattet. "
                    "Die einmalige Einrichtung wird nach erbrachter Leistung nicht erstattet. "
                    "Das gesetzliche Recht zur außerordentlichen Kündigung bleibt unberührt."
                ),
            }
        ],
    )
    op.add_column("customer_orders", sa.Column("offer_settings", postgresql.JSONB()))


def downgrade():
    op.drop_column("customer_orders", "offer_settings")
    op.drop_table("offer_settings")
