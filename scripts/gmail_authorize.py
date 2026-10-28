import sys

from app.mail_errors import MailConfigurationError, MailContextUnavailable, MailProviderError
from scripts.gmail_callback import await_code, callback_server
from scripts.gmail_setup import authorization_url, authorized_credentials, credential_destination, desktop_client, save_credentials


def main(arguments):
    if len(arguments) != 2:
        raise MailConfigurationError("Aufruf: just gmail-authorize <Desktop-Client-JSON> <neue-Zugangsdaten-JSON>")
    client = desktop_client(arguments[0])
    destination = credential_destination(arguments[1])
    with callback_server() as server:
        address, verifier, redirect = authorization_url(client, server)
        print("Im Browser dieses Rechners öffnen und das vorgesehene Gmail-Postfach freigeben (15 Minuten gültig):", flush=True)
        print(address, flush=True)
        credentials = authorized_credentials(client, await_code(server), verifier, redirect)
    save_credentials(destination, credentials)
    print("Gmail-Zugang mit Dateirechten 0600 gespeichert. Es wurde keine E-Mail versendet.", flush=True)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (MailConfigurationError, MailContextUnavailable, MailProviderError, OSError) as error:
        detail = str(error) if isinstance(error, (MailConfigurationError, MailContextUnavailable)) else type(error).__name__
        print("Gmail-Anmeldung fehlgeschlagen: " + detail, file=sys.stderr)
        raise SystemExit(1) from None
