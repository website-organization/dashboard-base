from app.invoice_creation import create_invoice
from app.website_build import create_website
from app.website_preview import check_preview

handlers = {"INVOICE": create_invoice, "BUILD": create_website, "PREVIEW": check_preview}
