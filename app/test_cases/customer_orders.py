import unittest
from copy import deepcopy
from unittest.mock import patch

from flask import Flask, session
from werkzeug.exceptions import BadRequest, Forbidden

from app.customer_offer import confirmation, serializer, verify_confirmation
from app.customer_orders import billing_details, billing_fields


def buyer_profile():
    return {
        "company_name": "Own Testbetrieb",
        "street": "Own Teststraße 1",
        "postal_code": "00000",
        "city": "Own Testort",
        "country_code": "DE",
        "email": "own-buyer@example.invalid",
    }


class CustomerOrderCases(unittest.TestCase):
    def test_buyer_field_lengths_at_and_around_maximum(self):
        for field, maximum in billing_fields.items():
            if field in {"country_code", "email"}:
                continue
            for size in [maximum - 1, maximum, maximum + 1]:
                value = {**buyer_profile(), field: "x" * size}
                with self.subTest(field=field, size=size):
                    if size > maximum:
                        with self.assertRaises(BadRequest):
                            billing_details(value)
                    else:
                        self.assertEqual(billing_details(value)[field], value[field])
        for size in [253, 254, 255]:
            address = "a" * 64 + "@" + "b" * 63 + "." + "c" * 63 + "." + "d" * (size - 193)
            self.assertEqual(len(address), size)
            with self.subTest(email_size=size):
                if size > 254:
                    with self.assertRaises(BadRequest):
                        billing_details({**buyer_profile(), "email": address})
                else:
                    self.assertEqual(billing_details({**buyer_profile(), "email": address})["email"], address)

    def test_buyer_invalid_types_empty_controls_and_unicode_fail_closed(self):
        for field in billing_fields:
            for value in [None, True, 1, [], {}, "", " ", "bad\x00", "bad\n", "bad\x7f", "bad\ud800"]:
                with self.subTest(field=field, value=value), self.assertRaises(BadRequest):
                    billing_details({**buyer_profile(), field: value})

    def test_buyer_exact_fields_normalization_country_and_email(self):
        original = {**buyer_profile(), "company_name": "  Eigener Prüfstand äöü  "}
        before = deepcopy(original)
        self.assertEqual(billing_details(original)["company_name"], "Eigener Prüfstand äöü")
        self.assertEqual(original, before)
        for value in [None, [], 1, {**original, "extra": "own"}, {key: content for key, content in original.items() if key != "city"}]:
            with self.subTest(value=value), self.assertRaises(BadRequest):
                billing_details(value)
        for field, values in {"country_code": ["de", "D", "DEU", "12"], "email": ["a", "a@", "@example.org", "Name <a@example.org>"]}.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(BadRequest):
                    billing_details({**original, field: value})

    def test_signed_order_confirmation_requires_customer_nonce_and_valid_token(self):
        application = Flask(__name__)
        application.secret_key = "own-isolated-order-key"
        configured = {"version": "own-offer-1", "digest": "a" * 64}
        with application.test_request_context("/"):
            token = confirmation("own-customer", configured)
            signed = verify_confirmation("own-customer", token)
            self.assertEqual(signed, {"customer_id": "own-customer", "nonce": session["customer_order_nonce"], **configured})
            for value in [None, [], 1, "", "bad", "a" * 2001, serializer().dumps(["wrong-container"])]:
                with self.subTest(value=value), self.assertRaises(Forbidden):
                    verify_confirmation("own-customer", value)
            with self.assertRaises(Forbidden):
                verify_confirmation("foreign-customer", token)
            session["customer_order_nonce"] = "different-session"
            with self.assertRaises(Forbidden):
                verify_confirmation("own-customer", token)
            session.pop("customer_order_nonce")
            with self.assertRaises(Forbidden):
                verify_confirmation("own-customer", token)

    def test_signed_order_confirmation_exact_expiration_and_future_timestamp(self):
        application = Flask(__name__)
        application.secret_key = "own-isolated-order-time-key"
        with application.test_request_context("/"):
            with patch("itsdangerous.timed.time.time", return_value=1000):
                token = confirmation("own-customer", {"version": "own-1", "digest": "a" * 64})
            for now, accepted in [(999, False), (1000, True), (2799, True), (2800, True), (2801, False)]:
                with self.subTest(age=now - 1000), patch("itsdangerous.timed.time.time", return_value=now):
                    if accepted:
                        self.assertEqual(verify_confirmation("own-customer", token)["customer_id"], "own-customer")
                    else:
                        with self.assertRaises(Forbidden):
                            verify_confirmation("own-customer", token)
