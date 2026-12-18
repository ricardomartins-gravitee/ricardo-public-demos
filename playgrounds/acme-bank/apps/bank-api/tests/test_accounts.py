"""The account routes: the token is checked, and a customer reaches only their own accounts.

Introspection is replaced here. What the request to Access Management contains is tested on auth.introspect.
"""
import os
import unittest
from unittest import mock

from starlette.testclient import TestClient

import auth
import server

ALICE = {"role": "customer", "customer_id": "C-1001", "accounts": ["ACC-1001", "ACC-1002"]}
BOB = {"role": "customer", "customer_id": "C-2001", "accounts": ["ACC-2001"]}
TINA = {"role": "teller"}
SAM = {"role": "staff"}
PEOPLE = {"alice": ALICE, "bob": BOB, "tina": TINA, "sam": SAM}


def claims_of(token):
    if token not in PEOPLE:
        raise auth.Denied(401, "unauthorized", "The token is not valid.")
    return PEOPLE[token]


class Accounts(unittest.TestCase):
    def setUp(self):
        server.LEDGER.reset()
        self.client = TestClient(server.build("accounts"))
        self.introspect = mock.patch("auth.introspect", side_effect=claims_of)
        self.introspect.start()
        self.addCleanup(self.introspect.stop)

    def auth(self, who):
        return {"Authorization": f"Bearer {who}"}

    def test_a_call_with_no_token_is_refused(self):
        answer = self.client.get("/accounts", params={"customer_id": "C-1001"})
        self.assertEqual((answer.status_code, answer.json()["error"]), (401, "unauthorized"))
        self.assertEqual(answer.json()["message"], "Sign in to use this.")

    def test_a_token_access_management_rejects_is_refused(self):
        answer = self.client.get("/accounts", params={"customer_id": "C-1001"}, headers=self.auth("no-one"))
        self.assertEqual((answer.status_code, answer.json()["message"]), (401, "The token is not valid."))

    def test_alice_reads_her_own_accounts_and_not_bobs(self):
        own = self.client.get("/accounts", params={"customer_id": "c-1001"}, headers=self.auth("alice"))
        self.assertEqual(own.status_code, 200)
        self.assertEqual([row["account_id"] for row in own.json()["accounts"]], ["ACC-1001", "ACC-1002"])
        other = self.client.get("/accounts", params={"customer_id": "C-2001"}, headers=self.auth("alice"))
        self.assertEqual((other.status_code, other.json()["message"]), (403, "A customer sees only their own accounts."))

    def test_alice_reads_her_own_balance_and_not_another_account(self):
        own = self.client.get("/accounts/ACC-1002", headers=self.auth("alice"))
        self.assertEqual(own.json()["balance"], 15300.00)
        other = self.client.get("/accounts/ACC-2001", headers=self.auth("alice"))
        self.assertEqual(other.json()["message"], "A customer uses only their own accounts.")
        rows = self.client.get("/accounts/ACC-1001/transactions", params={"limit": 2}, headers=self.auth("alice"))
        self.assertEqual(rows.json()["count"], 2)
        refused = self.client.get("/accounts/ACC-2001/transactions", headers=self.auth("alice"))
        self.assertEqual(refused.status_code, 403)

    def test_alice_moves_her_own_money_and_not_bobs(self):
        done = self.client.post("/transfers", headers=self.auth("alice"),
                                json={"from_account": "ACC-1001", "to_account": "ACC-2001", "amount": 10, "reference": "lunch"})
        self.assertEqual(done.status_code, 200)
        self.assertEqual(done.json()["new_balance"], 4810.55)
        refused = self.client.post("/transfers", headers=self.auth("alice"),
                                   json={"from_account": "ACC-2001", "to_account": "ACC-1001", "amount": 10})
        self.assertEqual(refused.json()["message"], "A customer uses only their own accounts.")
        self.assertEqual(self.client.get("/accounts/ACC-2001", headers=self.auth("bob")).json()["balance"], 930.10)

    def test_a_customer_cannot_freeze_a_card(self):
        answer = self.client.post("/cards/CARD-1001/freeze", headers=self.auth("alice"), json={"reason": "lost"})
        self.assertEqual(answer.json()["message"], "Only a teller may freeze a card.")

    def test_a_teller_reads_any_customer_and_freezes_a_card_and_does_not_move_money(self):
        listed = self.client.get("/accounts", params={"customer_id": "C-9001"}, headers=self.auth("tina"))
        self.assertEqual([row["account_id"] for row in listed.json()["accounts"]], ["ACC-9001"])
        frozen = self.client.post("/cards/CARD-9001/freeze", headers=self.auth("tina"), json={"reason": "lost"})
        self.assertEqual(frozen.json()["previous_status"], "ACTIVE")
        moved = self.client.post("/transfers", headers=self.auth("tina"),
                                 json={"from_account": "ACC-1001", "to_account": "ACC-2001", "amount": 1})
        self.assertEqual(moved.json()["message"], "A teller does not move a customer's money.")
        missing = self.client.get("/accounts", params={"customer_id": "C-5"}, headers=self.auth("tina"))
        self.assertEqual(missing.status_code, 404)

    def test_staff_may_not_use_an_account(self):
        answer = self.client.get("/accounts/ACC-1001", headers=self.auth("sam"))
        self.assertEqual(answer.json()["message"], "Staff may not use a customer's accounts.")

    def test_a_freeze_needs_a_reason_and_a_transfer_needs_a_number(self):
        freeze = self.client.post("/cards/CARD-1001/freeze", headers=self.auth("tina"), json={})
        self.assertEqual(freeze.status_code, 400)
        transfer = self.client.post("/transfers", headers=self.auth("alice"),
                                    json={"from_account": "ACC-1001", "to_account": "ACC-2001", "amount": "10"})
        self.assertEqual(transfer.status_code, 400)
        self.assertEqual(self.client.get("/accounts/ACC-1001", headers=self.auth("alice")).json()["balance"], 4820.55)

    def test_reset_needs_the_admin_token_and_puts_the_balances_back(self):
        self.client.post("/transfers", headers=self.auth("alice"),
                         json={"from_account": "ACC-1001", "to_account": "ACC-2001", "amount": 600})
        refused = self.client.post("/admin/reset", headers={"X-Admin-Token": "wrong"})
        self.assertEqual(refused.status_code, 403)
        self.assertEqual(self.client.get("/accounts/ACC-1001", headers=self.auth("alice")).json()["balance"], 4220.55)
        with mock.patch.dict(os.environ, {"ADMIN_TOKEN": "demo-admin-token"}):
            answer = self.client.post("/admin/reset", headers={"X-Admin-Token": "demo-admin-token"})
        self.assertEqual(answer.json(), {"status": "reset"})
        self.assertEqual(self.client.get("/accounts/ACC-1001", headers=self.auth("alice")).json()["balance"], 4820.55)

    def test_the_public_app_does_not_serve_the_account_routes(self):
        public = TestClient(server.build("public"))
        self.assertEqual(public.get("/accounts", headers=self.auth("alice")).status_code, 404)
        self.assertEqual(public.get("/branches").status_code, 200)
        accounts = TestClient(server.build("accounts"))
        self.assertEqual(accounts.get("/branches").status_code, 404)
        self.assertEqual(accounts.get("/health").json(), {"status": "ok"})


class Introspection(unittest.TestCase):
    def setUp(self):
        auth.clear_cache()

    def test_an_active_token_keeps_the_claims_am_returns(self):
        token = jwt({"role": "customer", "customer_id": "C-1001", "accounts": ["ACC-1001"]})
        seen = {}

        def fetch(url, data, headers, timeout=5):
            seen["url"] = url
            seen["body"] = data.decode()
            seen["authorization"] = headers["Authorization"]
            return 200, {"active": True, "role": "customer", "customer_id": "C-1001", "accounts": ["ACC-1001"]}

        with mock.patch.dict(os.environ, {"AM_INTROSPECT_URL": "http://am/introspect", "AM_CLIENT_ID": "acme-bank-mcp",
                                           "AM_CLIENT_SECRET": "secret"}), mock.patch("auth.fetch", fetch):
            claims = auth.introspect(token)
        self.assertEqual(claims["customer_id"], "C-1001")
        self.assertEqual(seen["url"], "http://am/introspect")
        self.assertIn(f"token={token}", seen["body"])
        self.assertTrue(seen["authorization"].startswith("Basic "))
        self.assertNotIn("secret", seen["body"])

    def test_claims_am_leaves_out_are_read_from_the_token_it_accepted(self):
        token = jwt({"role": "customer", "customer_id": "C-2001", "accounts": ["ACC-2001"]})
        with mock.patch.dict(os.environ, {"AM_INTROSPECT_URL": "http://am/introspect", "AM_CLIENT_ID": "id",
                                           "AM_CLIENT_SECRET": "secret"}), \
                mock.patch("auth.fetch", lambda *args, **kwargs: (200, {"active": True})):
            claims = auth.introspect(token)
        self.assertEqual(claims["accounts"], ["ACC-2001"])

    def test_an_inactive_token_and_an_am_that_is_down_are_refused(self):
        with mock.patch.dict(os.environ, {"AM_INTROSPECT_URL": "http://am/introspect", "AM_CLIENT_ID": "id",
                                           "AM_CLIENT_SECRET": "secret"}):
            with mock.patch("auth.fetch", lambda *args, **kwargs: (200, {"active": False})):
                with self.assertRaises(auth.Denied) as inactive:
                    auth.introspect("nope")
            self.assertEqual(inactive.exception.status, 401)
            with mock.patch("auth.fetch", side_effect=auth.Denied(503, "unavailable", "Access Management did not answer.")):
                with self.assertRaises(auth.Denied) as down:
                    auth.introspect("nope")
            self.assertEqual(down.exception.status, 503)

    def test_a_second_call_with_the_same_token_does_not_ask_again(self):
        token = jwt({"role": "teller"})
        fetch = mock.Mock(return_value=(200, {"active": True, "role": "teller"}))
        with mock.patch.dict(os.environ, {"AM_INTROSPECT_URL": "http://am/introspect", "AM_CLIENT_ID": "id",
                                           "AM_CLIENT_SECRET": "secret"}), mock.patch("auth.fetch", fetch):
            auth.introspect(token)
            auth.introspect(token)
        self.assertEqual(fetch.call_count, 1)


def jwt(claims):
    """A token whose payload is these claims. The signature is not real: introspection is what accepts it."""
    import base64
    import json
    body = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    return f"eyJhbGciOiJub25lIn0.{body}.sig"
