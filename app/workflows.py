from app.invoice_creation import create_invoice
from app.website_build import create_website

handlers = {"INVOICE": create_invoice, "BUILD": create_website}
