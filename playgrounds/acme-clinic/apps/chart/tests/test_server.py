import unittest
from datetime import date

from starlette.testclient import TestClient

import server
from records import build


class ChartTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(server.app)

    def setUp(self):
        server.PACKETS.clear()

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_two_simulated_patients(self):
        body = self.client.get("/v1/patients").json()
        self.assertTrue(body["simulated"])
        self.assertEqual([row["id"] for row in body["patients"]], ["maya-chen", "owen-brooks"])

    def test_maya_has_both_kinds_of_evidence(self):
        body = self.client.get("/v1/patients/maya-chen/chart").json()
        kinds = {item["kind"] for item in body["evidence"]}
        self.assertEqual(kinds, {"physical-exam", "conservative-therapy"})
        self.assertEqual(body["order"]["id"], "ORD-1042")

    def test_owen_has_no_therapy_note(self):
        body = self.client.get("/v1/patients/owen-brooks/chart").json()
        kinds = {item["kind"] for item in body["evidence"]}
        self.assertEqual(kinds, {"physical-exam"})

    def test_patient_stamp_cannot_read_the_chart(self):
        response = self.client.get("/v1/patients/maya-chen/chart", headers={"X-Acme-Clinic-Actor": "patient"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"], "forbidden")

    def test_patient_stamp_reads_only_a_released_result(self):
        response = self.client.get("/v1/patients/maya-chen/results", headers={"X-Acme-Clinic-Actor": "patient"})
        self.assertEqual(response.status_code, 200)
        rows = response.json()["results"]
        self.assertEqual([row["id"] for row in rows], ["RES-20"])
        self.assertTrue(all(row["released"] for row in rows))

    def test_clinic_stamp_holds_a_packet(self):
        response = self.client.post(
            "/v1/packets",
            headers={"X-Acme-Clinic-Actor": "clinic"},
            json={"patient": "maya-chen", "order": "ORD-1042"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["status"], "waiting-for-clinician")
        self.assertEqual(response.json()["id"], "PKT-1")

    def test_patient_stamp_cannot_hold_a_packet(self):
        response = self.client.post(
            "/v1/packets",
            headers={"X-Acme-Clinic-Actor": "patient"},
            json={"patient": "maya-chen", "order": "ORD-1042"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(server.PACKETS, [])

    def test_dates_stay_inside_the_rule_when_counted_from_today(self):
        chart = build(date(2026, 12, 17))
        exam = chart["charts"]["maya-chen"]["evidence"][0]["on"]
        self.assertEqual(exam, "2026-12-07")

    def test_gateway_prefix_reaches_the_same_chart(self):
        direct = self.client.get("/v1/patients/maya-chen/chart").json()
        prefixed = self.client.get("/acme-clinic/v1/patients/maya-chen/chart").json()
        self.assertEqual(prefixed, direct)
