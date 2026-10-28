import json
import urllib.error
import urllib.parse
import urllib.request

from app.mail_errors import MailProviderError


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, url):
        return None


def google_request(url, data=None, token=None, method=None):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if data is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()).open(request, timeout=25) as response:
            content = response.read(12 * 1024 * 1024 + 1)
        if len(content) > 12 * 1024 * 1024:
            raise MailProviderError()
        result = json.loads(content) if content else {}
        if not isinstance(result, dict):
            raise MailProviderError()
        return result
    except urllib.error.HTTPError as error:
        error.close()
        raise MailProviderError(error.code) from None
    except (OSError, ValueError):
        raise MailProviderError() from None


def token_request(fields):
    data = urllib.parse.urlencode(fields).encode()
    request = urllib.request.Request("https://oauth2.googleapis.com/token", data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect()).open(request, timeout=25) as response:
            content = response.read(65537)
        if len(content) > 65536:
            raise MailProviderError()
        result = json.loads(content)
        if not isinstance(result, dict) or not isinstance(result.get("access_token"), str) or not result["access_token"]:
            raise MailProviderError()
        return result
    except urllib.error.HTTPError as error:
        error.close()
        raise MailProviderError(error.code) from None
    except (OSError, ValueError, AttributeError):
        raise MailProviderError() from None


def refresh_access(credentials):
    fields = {**{name: credentials[name] for name in ["client_id", "client_secret", "refresh_token"]}, "grant_type": "refresh_token"}
    return token_request(fields)["access_token"]
