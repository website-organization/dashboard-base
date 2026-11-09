import os


def mock_browser_settings():
    return {
        **{name: os.environ.get(name) for name in ("MOCK_BROWSER_REQUESTS", "MOCK_BROWSER_RESPONSES")},
        "MOCK_BROWSER_UID": int(os.environ.get("MOCK_BROWSER_UID", "10002")),
    }
