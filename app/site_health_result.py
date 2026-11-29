from urllib.parse import urlsplit

from app.local_preview_configuration import local_preview_endpoint


def inspection_result(details, url, authorization=None, anonymous_status=401):
    parsed = urlsplit(url)
    failures = []
    http = details["http"]
    try:
        redirect = urlsplit(http["location"])
        expected_port = 5443 if local_preview_endpoint(url) else 443
        redirected = redirect.scheme == "https" and redirect.hostname == parsed.hostname and (redirect.port or 443) == expected_port
        redirected = redirected and redirect.username is None and redirect.password is None and redirect.path in {"", "/"}
        redirected = redirected and not redirect.query and not redirect.fragment
    except ValueError:
        redirected = False
    if http["status"] not in {301, 302, 307, 308} or not redirected:
        failures.append("HTTP_REDIRECT_FAILED")
    if details["https"]["status"] != 200 or not details["https"]["html"]:
        failures.append("HTTPS_CONTENT_FAILED")
    if authorization and details["https_anonymous"]["status"] != anonymous_status:
        failures.append("PREVIEW_AUTH_FAILED")
    return {"status": "FAILED" if failures else "PASSED", "failures": failures, "responses": details}
