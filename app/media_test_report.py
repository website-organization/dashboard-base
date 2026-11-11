import ast
import hashlib


def valid_media_report(report, payload):
    if not isinstance(report, dict) or report.get("classification") != "INTEGRATION_WITH_REAL_PDF_VIDEO_TOOLS":
        return False
    checks = report.get("checks")
    if not isinstance(checks, list) or not checks:
        return False
    expected = set()
    try:
        for path, source in payload["test_sources"].items():
            for record in ast.parse(source).body:
                if isinstance(record, ast.ClassDef):
                    for method in record.body:
                        if isinstance(method, ast.FunctionDef) and method.name.startswith("test_"):
                            expected.add(path.removesuffix(".py").replace("/", ".") + "." + record.name + "." + method.name)
    except (SyntaxError, TypeError):
        return False
    seen = set()
    for check in checks:
        if not isinstance(check, dict) or not isinstance(check.get("id"), str) or check["id"] in seen or check["id"] not in expected:
            return False
        seen.add(check["id"])
        if check.get("status") not in ("PASSED", "FAILED") or type(check.get("duration_ms")) is not int or check["duration_ms"] < 0:
            return False
        if not isinstance(check.get("errors"), list) or any(not isinstance(error, str) for error in check["errors"]):
            return False
        if (
            not isinstance(check.get("cases"), list)
            or any(not isinstance(case, dict) or case.get("status") != "PASSED" for case in check["cases"])
            and check["status"] == "PASSED"
        ):
            return False
        if check["status"] == "PASSED" and check["errors"]:
            return False
    coverage = report.get("coverage")
    tools = report.get("tools")
    return bool(
        seen == expected
        and report.get("status") == ("PASSED" if all(check["status"] == "PASSED" for check in checks) else "FAILED")
        and report.get("app_sources") == payload["app_sources"]
        and report.get("test_sources") == {name: hashlib.sha256(source.encode()).hexdigest() for name, source in payload["test_sources"].items()}
        and isinstance(coverage, dict)
        and isinstance(coverage.get("files"), dict)
        and isinstance(coverage.get("totals"), dict)
        and isinstance(tools, dict)
        and set(tools) == {"ffmpeg", "ffprobe", "pdfinfo", "pdftotext", "pdftoppm"}
        and all(isinstance(version, str) and version for version in tools.values())
    )
