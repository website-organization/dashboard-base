import unittest
from contextlib import ExitStack
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch


class ProviderResponse(BytesIO):
    def __init__(self, content):
        super().__init__(content)
        self.read_sizes = []

    def read(self, size=-1):
        self.read_sizes.append(size)
        return super().read(size)


class GoogleHttpCase(unittest.TestCase):
    def setUp(self):
        boundary = ExitStack()
        self.addCleanup(boundary.close)
        self.replies, self.requests, self.handlers = [], [], []
        boundary.enter_context(patch("app.gmail_http.urllib.request.build_opener", side_effect=self.opener))

    def opener(self, *handlers):
        self.handlers.append(handlers)
        return SimpleNamespace(open=self.open)

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        response = self.replies.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    def reply(self, content):
        response = ProviderResponse(content)
        self.replies.append(response)
        return response
