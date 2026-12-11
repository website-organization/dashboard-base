from app.routes.admin_customers import admin_customers
from app.routes.admin_preview import admin_preview
from app.routes.admin_review import admin_review
from app.routes.admin_tests import admin_tests
from app.routes.authentication import authentication
from app.routes.billing_settings import billing_settings
from app.routes.customer_domains import customer_domains
from app.routes.customer_forms import customer_forms
from app.routes.customer_pages import customer_pages
from app.routes.customer_portal import customer_portal
from app.routes.customers import customers
from app.routes.demo_cleanup import demo_cleanup
from app.routes.e2e_tests import e2e_tests
from app.routes.hosting import hosting
from app.routes.hosting_authorization import hosting_authorization
from app.routes.imports import imports
from app.routes.interactive_tests import interactive_tests
from app.routes.job_controls import jobs
from app.routes.job_originals import job_originals
from app.routes.job_planning import job_planning
from app.routes.lead_workflow import lead_workflow_routes
from app.routes.leads import leads
from app.routes.mail import mail
from app.routes.mobile_viewer import mobile_viewer
from app.routes.mock_websites import mock_websites
from app.routes.offer_settings import offer_settings
from app.routes.payments import payments
from app.routes.portal_api import portal_api
from app.routes.portal_preview import portal_preview
from app.routes.portal_review import portal_review
from app.routes.preview_deletion import preview_deletion
from app.routes.preview_login import preview_login
from app.routes.public_pages import public_pages
from app.routes.targets import targets
from app.routes.website_access import website_access
from app.routes.website_approval import website_approval
from app.routes.website_forms import website_forms
from app.routes.website_health import website_health
from app.routes.websites import websites


def register_routes(application):
    for route in (
        authentication,
        admin_customers,
        admin_review,
        admin_preview,
        admin_tests,
        billing_settings,
        customer_pages,
        customer_portal,
        customer_domains,
        customer_forms,
        customers,
        demo_cleanup,
        e2e_tests,
        imports,
        interactive_tests,
        hosting,
        hosting_authorization,
        jobs,
        job_originals,
        job_planning,
        leads,
        lead_workflow_routes,
        mail,
        mock_websites,
        mobile_viewer,
        offer_settings,
        payments,
        portal_api,
        portal_preview,
        portal_review,
        public_pages,
        preview_login,
        preview_deletion,
        targets,
        website_access,
        website_approval,
        website_health,
        website_forms,
        websites,
    ):
        application.register_blueprint(route)
