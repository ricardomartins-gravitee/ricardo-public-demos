import json
import os
import unittest
from email.message import EmailMessage

from starlette.testclient import TestClient

import server
from questions import at_risk, held

LISTED = {
    "study": "aurora-1",
    "studyName": "AURORA-1",
    "samples": [
        {"id": "AUR-100", "consent": "active", "daysRemaining": 2, "location": "Freezer A", "stableUntil": "2026-12-19"},
        {"id": "AUR-101", "consent": "withdrawn", "daysRemaining": 20, "location": "Freezer A", "stableUntil": "2027-01-06"},
        {"id": "AUR-102", "consent": "active", "daysRemaining": 20, "location": "Freezer B", "stableUntil": "2027-01-06"},
    ],
}


class FakeResponse:
    def __init__(self, status, body):
        self.status = status
        self._body = json.dumps(body).encode("utf-8")
        self.headers = EmailMessage()

    def read(self):
        return self._body


class QuestionTests(unittest.TestCase):
    def test_stability_names_the_close_sample(self):
        body = at_risk(LISTED)
        self.assertEqual([row["id"] for row in body["samples"]], ["AUR-100"])

    def test_consent_names_the_withdrawn_sample(self):
        body = held(LISTED)
        self.assertEqual([row["id"] for row in body["samples"]], ["AUR-101"])
        self.assertEqual(body["samples"][0]["location"], "Freezer A")


class CallTests(unittest.TestCase):
    def test_partner_result_uses_the_partner_key_on_aurora(self):
        seen = {}

        def opener(request, timeout):
            seen["key"] = request.get_header("X-gravitee-api-key")
            seen["url"] = request.full_url
            return FakeResponse(201, {"sample": "AUR-100"})

        os.environ["ACME_LABS_GATEWAY_URL"] = "http://gateway:8082"
        os.environ["ACME_LABS_PARTNER_KEY"] = "partner-key"
        body = server.perform("result-partner-aurora", opener)
        self.assertEqual(body["status"], 201)
        self.assertEqual(seen["key"], "partner-key")
        self.assertEqual(seen["url"], "http://gateway:8082/acme-labs/v1/studies/aurora-1/results")

    def test_direct_birch_skips_the_gateway(self):
        seen = {}

        def opener(request, timeout):
            seen["key"] = request.get_header("X-gravitee-api-key")
            seen["url"] = request.full_url
            return FakeResponse(201, {"sample": "BIR-200"})

        os.environ["ACME_LABS_BACKEND_URL"] = "http://samples:8000"
        server.perform("result-direct-birch", opener)
        self.assertIsNone(seen["key"])
        self.assertEqual(seen["url"], "http://samples:8000/v1/studies/birch-2/results")

    def test_answer_reads_aurora_through_the_client(self):
        class Stub:
            def __init__(self):
                self.calls = []

            def call(self, name, arguments):
                self.calls.append((name, arguments))
                return LISTED

        stub = Stub()
        body = server.answer_for("samples-at-risk", client=stub)
        self.assertEqual(stub.calls, [("listStudySamples", {"id": "aurora-1"})])
        self.assertEqual([row["id"] for row in body["samples"]], ["AUR-100"])


class PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(server.app, base_url="http://localhost:8173")

    def test_post_from_another_origin_is_refused(self):
        response = self.client.post("/desk", json={"id": "samples-at-risk"}, headers={"Origin": "http://evil.example"})
        self.assertEqual(response.status_code, 403)

    def test_a_guide_action_returns_the_answer(self):
        original = server.answer_for
        server.answer_for = lambda action, client=None: {"samples": [{"id": "AUR-101"}]}
        try:
            response = self.client.post(
                "/desk",
                json={"id": "samples-consent"},
                headers={"Origin": "http://localhost:8173"},
            )
        finally:
            server.answer_for = original
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["answer"]["samples"][0]["id"], "AUR-101")
