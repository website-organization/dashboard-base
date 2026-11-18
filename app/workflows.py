from app.admin_test_runner import run_admin_tests
from app.bank_sync import sync_bank
from app.demo_cleanup import retire_demo
from app.domain_publishing import publish_domain
from app.e2e_sequence_runtime import advance_sequence
from app.hosting_schedule import sync_hosting
from app.invoice_creation import create_invoice
from app.mail_delivery import deliver_mail
from app.mail_receive import receive_mail
from app.mail_sync import sync_mail
from app.mock_run_dispatch import advance_mock_run
from app.payment_reconciliation import match_payments
from app.system_mail import deliver_system_mail
from app.website_build import create_website
from app.website_form_delivery import deliver_form_message
from app.website_health_schedule import scheduled_website_health
from app.website_preview import check_preview
from app.website_updates import update_website

handlers = {
    "WEBSITE_FORM_MAIL": deliver_form_message,
    "ADMIN_TEST": run_admin_tests,
    "E2E_SEQUENCE": advance_sequence,
    "WEBSITE_HEALTH": scheduled_website_health,
    "MOCK_RUN": advance_mock_run,
    "SYSTEM_MAIL": deliver_system_mail,
    "HOSTING_SYNC": sync_hosting,
    "DEMO_CLEANUP": retire_demo,
    "UPDATE": update_website,
    "PUBLISH": publish_domain,
    "PAYMENT_MATCH": match_payments,
    "BANK_SYNC": sync_bank,
    "INVOICE": create_invoice,
    "BUILD": create_website,
    "PREVIEW": check_preview,
    "MAIL": deliver_mail,
    "MAIL_SYNC": sync_mail,
    "MAIL_RECEIVE": receive_mail,
}
