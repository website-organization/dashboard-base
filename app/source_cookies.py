from email.message import Message
from http.cookiejar import CookieJar
from types import SimpleNamespace
from urllib.parse import urlsplit
from urllib.request import Request


class RedirectCookies:
    def __init__(self):
        self.cookies, self.origin, self.request = CookieJar(), None, None
        self.selection_url, self.used = None, False

    @property
    def variant_url(self):
        return self.selection_url if self.used else None

    def headers(self, url):
        parsed = urlsplit(url)
        origin = parsed.scheme, parsed.hostname.casefold(), parsed.port or (443 if parsed.scheme == "https" else 80)
        if origin != self.origin:
            self.cookies.clear()
            self.selection_url, self.used = None, False
        self.origin, self.request = origin, Request(url)
        self.cookies.add_cookie_header(self.request)
        headers = {"User-Agent": "WebsiteProject/1.0", "Accept-Encoding": "identity"}
        value = self.request.get_header("Cookie")
        if value:
            self.used = True
            if len(value) > 4096:
                raise ValueError("Weiterleitungs-Cookies sind zu umfangreich")
            headers["Cookie"] = value
        return headers

    def receive(self, response):
        fields = response.headers
        values = fields.get_all("Set-Cookie", []) if hasattr(fields, "get_all") else [response.getheader("Set-Cookie")]
        values = [value for value in values if value is not None]
        if len(values) > 20 or sum(map(len, values)) > 8192:
            raise ValueError("Weiterleitungs-Cookies sind zu umfangreich")
        headers = Message()
        for value in values:
            headers.add_header("Set-Cookie", value)
        if values and self.selection_url is None:
            self.selection_url = self.request.full_url
        self.cookies.extract_cookies(SimpleNamespace(info=lambda: headers), self.request)
        if len(self.cookies) > 20:
            raise ValueError("Zu viele Weiterleitungs-Cookies")
