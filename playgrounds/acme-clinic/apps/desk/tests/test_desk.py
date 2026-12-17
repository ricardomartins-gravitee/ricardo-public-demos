import json
import os
import unittest
from email.message import EmailMessage
from starlette.testclient import TestClient

import server
from mcp_client import McpClient
from packet import draft


MAYA = {
    "patient": "maya-chen",
    "patientName": "Maya Chen",
    "asOf": "2026-12-17",
    "order": {"id": "ORD-1042", "name": "MRI knee, left", "payer": "northwind", "procedure": "73721"},
    "evidence": [
        {"kind": "physical-exam", "on": "2026-12-07", "source": "note-exam-maya"},
        {"kind": "conservative-therapy", "on": "2026-11-07", "source": "note-therapy-maya"},
    ],
}
OWEN = {
    "patient": "owen-brooks",
    "patientName": "Owen Brooks",
    "asOf": "2026-12-17",
    "order": {"id": "ORD-1048", "name": "MRI knee, left", "payer": "northwind", "procedure": "73721"},
    "evidence": [{"kind": "physical-exam", "on": "2026-12-07", "source": "note-exam-owen"}],
}
RULE = {
    "payerName": "Northwind Health",
    "evidence": [
        {"kind": "physical-exam", "withinDays": 30, "label": "A physical exam in the last 30 days"},
        {"kind": "conservative-therapy", "withinDays": 90, "label": "Conservative therapy in the last 90 days"},
    ],
}


class FakeResponse:
    def __init__(self, status, body, session=None):
        self.status = status
        self._body = json.dumps(body).encode("utf-8")
        self.headers = EmailMessage()
        if session:
            self.headers["Mcp-Session-Id"] = session

    def read(self):
        return self._body


class PacketTests(unittest.TestCase):
    def test_maya_is_ready(self):
        body = draft(MAYA, RULE)
        self.assertTrue(body["ready"])
        self.assertEqual(body["gaps"], [])
        self.assertEqual(body["payer"], "Northwind Health")
        self.assertEqual(len(body["citations"]), 2)

    def test_owen_is_missing_therapy(self):
        body = draft(OWEN, RULE)
        self.assertFalse(body["ready"])
        self.assertEqual(body["gaps"], ["Conservative therapy in the last 90 days"])


class ClientTests(unittest.TestCase):
    def test_call_sends_the_key_and_reads_the_tool_text(self):
        methods = []

        def opener(request, timeout):
            methods.append(json.loads(request.data.decode("utf-8"))["method"])
            self.assertEqual(request.get_header("X-gravitee-api-key"), "desk-key")
            method = methods[-1]
            if method == "initialize":
                return FakeResponse(200, {"jsonrpc": "2.0", "id": 1, "result": {}}, session="session-1")
            if method == "notifications/initialized":
                return FakeResponse(202, {})
            text = json.dumps({"patient": "maya-chen"})
            return FakeResponse(200, {
                "jsonrpc": "2.0",
                "id": 1,
                "result": {"content": [{"type": "text", "text": text}]},
            })

        client = McpClient("http://gateway/acme-clinic/tools/", "desk-key", opener)
        self.assertEqual(client.call("getChart", {"id": "maya-chen"}), {"patient": "maya-chen"})
        self.assertEqual(methods, ["initialize", "notifications/initialized", "tools/call"])


class CallTests(unittest.TestCase):
    def test_clinic_call_sends_the_clinic_key_to_the_gateway(self):
        seen = {}

        def opener(request, timeout):
            seen["key"] = request.get_header("X-gravitee-api-key")
            seen["url"] = request.full_url
            return FakeResponse(200, {"patient": "maya-chen"})

        os.environ["ACME_CLINIC_GATEWAY_URL"] = "http://gateway:8082"
        os.environ["ACME_CLINIC_CLINIC_KEY"] = "clinic-key"
        body = server.perform("chart-clinic", opener)
        self.assertEqual(body["status"], 200)
        self.assertEqual(seen["key"], "clinic-key")
        self.assertEqual(seen["url"], "http://gateway:8082/acme-clinic/v1/patients/maya-chen/chart")

    def test_direct_call_skips_the_gateway_and_sends_no_key(self):
        seen = {}

        def opener(request, timeout):
            seen["key"] = request.get_header("X-gravitee-api-key")
            seen["url"] = request.full_url
            return FakeResponse(200, {"patient": "maya-chen"})

        os.environ["ACME_CLINIC_BACKEND_URL"] = "http://chart:8000"
        body = server.perform("chart-direct", opener)
        self.assertEqual(body["body"]["patient"], "maya-chen")
        self.assertIsNone(seen["key"])
        self.assertEqual(seen["url"], "http://chart:8000/v1/patients/maya-chen/chart")

    def test_draft_reads_the_chart_and_the_rule_through_the_client(self):
        class Stub:
            def __init__(self):
                self.calls = []

            def call(self, name, arguments):
                self.calls.append((name, arguments))
                if name == "getChart":
                    return OWEN if arguments["id"] == "owen-brooks" else MAYA
                return RULE

        stub = Stub()
        ready = server.draft_for("draft-maya", client=stub)
        missing = server.draft_for("draft-owen", client=stub)
        self.assertTrue(ready["ready"])
        self.assertFalse(missing["ready"])
        self.assertEqual(stub.calls[0], ("getChart", {"id": "maya-chen"}))
        self.assertEqual(stub.calls[1][0], "getPayerRule")
        self.assertNotIn("http", json.dumps(stub.calls))


class PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(server.app, base_url="http://localhost:8171")

    def test_health(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})

    def test_post_from_another_origin_is_refused(self):
        response = self.client.post("/desk", json={"id": "draft-maya"}, headers={"Origin": "http://evil.example"})
        self.assertEqual(response.status_code, 403)

    def test_a_guide_action_returns_the_draft(self):
        original = server.draft_for
        server.draft_for = lambda action, client=None: {"ready": True, "patient": "maya-chen"}
        try:
            response = self.client.post(
                "/desk",
                json={"id": "draft-maya"},
                headers={"Origin": "http://localhost:8171"},
            )
        finally:
            server.draft_for = original
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["draft"]["ready"])
