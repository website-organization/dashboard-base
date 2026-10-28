from alembic import op

revision = "demo_mail_bridge_25"
down_revision = "demo_access_default_24"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""CREATE FUNCTION demo_mail_authorization_25() RETURNS trigger LANGUAGE plpgsql AS $bridge$
BEGIN
    IF NEW.status = 'ACCEPTED' AND NEW.customer_id IS NOT NULL AND NEW.authorization_digest IS NULL THEN
        NEW.authorization_digest := encode(sha256(convert_to(NEW.customer_id, 'UTF8')), 'hex');
    END IF;
    RETURN NEW;
END;
$bridge$""")
    op.execute(
        "CREATE TRIGGER demo_mail_authorization_25 BEFORE INSERT OR UPDATE ON mail_receipts "
        "FOR EACH ROW EXECUTE FUNCTION demo_mail_authorization_25()"
    )


def downgrade():
    op.execute("DROP TRIGGER IF EXISTS demo_mail_authorization_25 ON mail_receipts")
    op.execute("DROP FUNCTION IF EXISTS demo_mail_authorization_25()")
