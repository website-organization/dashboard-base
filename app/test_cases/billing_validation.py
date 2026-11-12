import unittest
from copy import deepcopy

from werkzeug.exceptions import BadRequest

from app.billing_settings_validation import billing_limits, missing_fields, validate_profile
from app.test_cases.billing import profile


class BillingValidationCases(unittest.TestCase):
    def test_all_field_length_boundaries(self):
        specialized = {"country_code", "email", "tax_rate"}
        for field, maximum in billing_limits.items():
            if field in specialized:
                continue
            for length in [maximum - 1, maximum, maximum + 1]:
                with self.subTest(field=field, length=length):
                    body = {**profile(), field: "a" * length}
                    if length > maximum:
                        with self.assertRaises(BadRequest):
                            validate_profile(body)
                    else:
                        self.assertEqual(validate_profile(body)[field], "a" * length)

    def test_missing_extra_and_wrong_container(self):
        original = profile()
        for value in [None, [], "", {**original, "unexpected": "x"}, {key: value for key, value in original.items() if key != "version"}]:
            with self.subTest(value=value), self.assertRaises(BadRequest):
                validate_profile(value)

    def test_field_types_encoding_and_controls(self):
        generic = [None, 1, True, [], {}, "\x00", "\n", "\r", "\x7f", "\ud800"]
        cases = [("company_name", value) for value in generic]
        cases += [(field, value) for field in billing_limits if field != "company_name" for value in [None, "\n", "\ud800"]]
        for field, value in cases:
            with self.subTest(field=field, value=value), self.assertRaises(BadRequest):
                validate_profile({**profile(), field: value})

    def test_version_and_boolean_types(self):
        for change in [{"version": value} for value in [None, True, 0, -1, "1", 1.0]] + [{"tax_included": value} for value in [None, 0, 1, "false"]]:
            with self.subTest(change=change), self.assertRaises(BadRequest):
                validate_profile({**profile(), **change})

    def test_required_operator_and_normalization(self):
        for field in ["company_name", "street_name", "house_number", "postal_code", "city", "country_code", "country_name", "email"]:
            with self.subTest(field=field), self.assertRaises(BadRequest):
                validate_profile({**profile(), field: " "})
        original = {**profile(), "company_name": "  Prüfgesellschaft äöü  ", "tax_rate": "19.5"}
        unchanged = deepcopy(original)
        validated = validate_profile(original)
        self.assertEqual(validated["company_name"], "Prüfgesellschaft äöü")
        self.assertEqual(validated["tax_rate"], "19.50")
        self.assertEqual(original, unchanged)

    def test_country_and_email_format(self):
        formats = {"country_code": ["de", "D", "DEU", "12"], "email": ["a", "a@", "@example.org", "Name <a@example.org>", '"a"@example.org']}
        for field, values in formats.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(BadRequest):
                    validate_profile({**profile(), field: value})

    def test_email_exact_length_boundary(self):
        for length in [253, 254, 255]:
            with self.subTest(length=length):
                email = "a" * 64 + "@" + "b" * 63 + "." + "c" * 63 + "." + "d" * (length - 193)
                self.assertEqual(len(email), length)
                body = {**profile(), "email": email}
                original = deepcopy(body)
                if length == 255:
                    with self.assertRaises(BadRequest):
                        validate_profile(body)
                else:
                    self.assertEqual(validate_profile(body)["email"], email)
                self.assertEqual(body, original)

    def test_each_missing_required_field_is_reported_without_mutation(self):
        required = {"company_name", "street_name", "house_number", "postal_code", "city", "country_code", "country_name"}
        required.update({"email", "tax_id", "iban", "tax_rate"})
        complete = {**profile(), "iban": "Testkonto", "tax_id": "Teststeuer"}
        for field in sorted(required):
            with self.subTest(field=field):
                body = {**complete, field: ""}
                original = deepcopy(body)
                self.assertEqual(missing_fields(body), [field])
                self.assertEqual(body, original)
        self.assertEqual(missing_fields({}), sorted(required))
        self.assertEqual(missing_fields({**complete, "bic": "", "tax_exemption": ""}), [])

    def test_tax_boundary_and_missing_fields(self):
        for value, expected in [("", ""), ("0", "0.00"), ("0.01", "0.01"), ("99.99", "99.99"), ("100", "100.00")]:
            with self.subTest(value=value):
                self.assertEqual(validate_profile({**profile(), "tax_rate": value})["tax_rate"], expected)
        complete = {**profile(), "iban": "Testkonto", "tax_id": "Teststeuer"}
        self.assertEqual(missing_fields(complete), [])
        self.assertEqual(missing_fields({**complete, "tax_rate": "0"}), ["tax_exemption"])
        self.assertEqual(missing_fields({**complete, "tax_rate": "0", "tax_exemption": "Befreit"}), [])
