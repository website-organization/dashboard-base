import unittest


def child_record(identifier="tax-exclusive"):
    return {
        "id": identifier,
        "name": "Own check",
        "status": "PASSED",
        "duration_ms": 1,
        "message": None,
        "cases": [{"name": "Own case", "status": "PASSED", "duration_ms": 1, "message": None, "kind": "EXAMPLE"}],
    }


class ParameterFailure(unittest.TestCase):
    def exercise(self):
        for value in [1, 2]:
            with self.subTest(value=value):
                self.assertEqual(value, 1)


class SkippedCase(unittest.TestCase):
    def exercise(self):
        self.skipTest("Own controlled skip")


class SetupFailure(unittest.TestCase):
    def setUp(self):
        raise ValueError("Own controlled setup error")

    def exercise(self):
        self.fail("Must not execute")


class TeardownFailure(unittest.TestCase):
    def exercise(self):
        with self.subTest(value=1):
            self.assertTrue(True)

    def tearDown(self):
        raise ValueError("Own controlled teardown error")


class ExpectedFailure(unittest.TestCase):
    @unittest.expectedFailure
    def exercise(self):
        self.fail("Own expected failure")


class UnexpectedSuccess(unittest.TestCase):
    @unittest.expectedFailure
    def exercise(self):
        self.assertTrue(True)
