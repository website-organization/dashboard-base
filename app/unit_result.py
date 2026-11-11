import time
import unittest
from contextlib import contextmanager


class DetailedCase(unittest.TestCase):
    @contextmanager
    def example(self, **parameters):
        started = time.monotonic()
        error = None
        try:
            yield
        except Exception as caught:
            error = caught
            raise
        finally:
            result = self._outcome.result
            if isinstance(result, DetailedResult):
                result.example(parameters, started, error)


class DetailedResult(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.cases = []
        self.started = time.monotonic()
        self.last_case = self.started

    def example(self, parameters, started, error):
        self.cases.append(
            {
                "name": ", ".join(f"{key}={value!r}" for key, value in parameters.items()),
                "status": "FAILED" if error else "PASSED",
                "duration_ms": max(0, round((time.monotonic() - started) * 1000)),
                "message": f"{type(error).__name__}: {error}" if error else None,
                "kind": "PROPERTY_EXAMPLE",
            }
        )

    def addSubTest(self, test, subtest, error):
        super().addSubTest(test, subtest, error)
        self.cases.append(
            {
                "name": str(subtest),
                "status": "FAILED" if error else "PASSED",
                "duration_ms": max(0, round((time.monotonic() - self.last_case) * 1000)),
                "message": self._exc_info_to_string(error, test)[-8000:] if error else None,
                "kind": "PARAMETERIZED",
            }
        )
        self.last_case = time.monotonic()

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.cases.append({"name": str(test), "status": "SKIPPED", "duration_ms": 0, "message": reason, "kind": "EXAMPLE"})


def execute_unit(identifier, entry):
    name, case, method = entry
    result = DetailedResult()
    case(method).run(result)
    failures = result.failures + result.errors
    message = failures[0][1][-8000:] if failures else None
    if result.skipped:
        message = "Übersprungen: " + "; ".join(reason for _, reason in result.skipped)
    if result.expectedFailures or result.unexpectedSuccesses:
        message = "Erwartete Fehler oder unerwartete Erfolge erfüllen keine erfolgreiche fachliche Abnahme."
    status = "PASSED" if result.testsRun == 1 and result.wasSuccessful() and not result.skipped and not result.expectedFailures else "FAILED"
    duration = max(0, round((time.monotonic() - result.started) * 1000))
    if not result.cases:
        result.cases.append({"name": name, "status": status, "duration_ms": duration, "message": message, "kind": "EXAMPLE"})
    return {"id": identifier, "name": name, "status": status, "duration_ms": duration, "message": message, "cases": result.cases}
