import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

from flask import abort, current_app


def send_customer_form(recipient, reply_to, body):
    sender = "formulare@bievjucs-websites.de"
    password = current_app.config.get("WEBSITE_FORM_SMTP_PASSWORD")
    password_file = current_app.config.get("WEBSITE_FORM_SMTP_PASSWORD_FILE")
    if not password and password_file:
        try:
            password = Path(password_file).read_text().rstrip("\r\n")
        except (OSError, UnicodeError):
            abort(503, "Der Formularversand ist derzeit nicht verfügbar.")
    if not password:
        abort(503, "Der Formularversand ist derzeit nicht verfügbar.")
    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    if reply_to:
        message["Reply-To"] = reply_to
    message["Subject"] = "Kontaktanfrage über Ihre Website"
    message["Date"] = formatdate(localtime=False)
    message["Message-ID"] = make_msgid(domain="bievjucs-websites.de")
    message.set_content(body)
    try:
        smtp = smtplib.SMTP("smtp.openxchange.eu", 587, timeout=10)
        try:
            smtp.starttls(context=ssl.create_default_context())
            smtp.login(sender, password)
            smtp.send_message(message, from_addr=sender, to_addrs=[recipient])
        finally:
            smtp.close()
    except (OSError, smtplib.SMTPException) as error:
        current_app.logger.warning("Formularversand über EuroDNS fehlgeschlagen: %s", type(error).__name__)
        abort(502, "Der Versand konnte nicht bestätigt werden.")
