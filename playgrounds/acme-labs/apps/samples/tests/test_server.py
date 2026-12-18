import unittest
from datetime import date

from starlette.testclient import TestClient

import server
from records import build

PARTNER = {"X-Acme-Labs-Actor": "partner", "X-Acme-Labs-Study": "aurora-1"}
LAB = {"X-Acme-Labs-Actor": "lab"}


class SampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(server.app)

    def setUp(self):
        server.RESULTS.clear()
        server.EXPORTS.clear()

    def test_health(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})

    def test_aurora_has_one_sample_inside_three_days(self):
        rows = self.client.get("/v1/studies/aurora-1/samples").json()["samples"]
        close = [row["id"] for row in rows if row["consent"] == "active" and row["daysRemaining"] <= 3]
        self.assertEqual(close, ["AUR-100"])

    def test_withdrawn_consent_stays_listed(self):
        rows = self.client.get("/v1/studies/aurora-1/samples").json()["samples"]
        withdrawn = [row["id"] for row in rows if row["consent"] == "withdrawn"]
        self.assertEqual(withdrawn, ["AUR-101"])

    def test_partner_cannot_read_birch(self):
        response = self.client.get("/v1/studies/birch-2/samples", headers=PARTNER)
        self.assertEqual(response.status_code, 403)

    def test_partner_posts_an_aurora_result(self):
        response = self.client.post(
            "/v1/studies/aurora-1/results",
            headers=PARTNER,
            json={"sample": "AUR-100", "name": "Hemoglobin", "value": "13.4"},
        )
        self.assertEqual(response.status_code, 201)
        listed = self.client.get("/v1/studies/aurora-1/samples").json()["samples"]
        aur = next(row for row in listed if row["id"] == "AUR-100")
        self.assertEqual(aur["results"][0]["value"], "13.4")

    def test_withdrawn_sample_rejects_a_result(self):
        response = self.client.post(
            "/v1/studies/aurora-1/results",
            headers=PARTNER,
            json={"sample": "AUR-101", "name": "Hemoglobin", "value": "13.4"},
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(server.RESULTS, [])

    def test_partner_cannot_export(self):
        response = self.client.post("/v1/studies/aurora-1/exports", headers=PARTNER)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(server.EXPORTS, [])

    def test_lab_export_waits(self):
        response = self.client.post("/v1/studies/aurora-1/exports", headers=LAB)
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json()["status"], "waiting-for-data-manager")

    def test_stability_is_counted_from_the_given_day(self):
        built = build(date(2026, 12, 17))
        aur = next(row for row in built["samples"] if row["id"] == "AUR-100")
        self.assertEqual(aur["stableUntil"], "2026-12-19")

    def test_gateway_prefix_reaches_the_same_list(self):
        direct = self.client.get("/v1/studies/aurora-1/samples").json()
        prefixed = self.client.get("/acme-labs/v1/studies/aurora-1/samples").json()
        self.assertEqual(prefixed, direct)
