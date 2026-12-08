"""The booking desk's MCP subscription is the one that receives its key."""

import unittest

import access_keys


RECORD = {
    "product": "aim-agents",
    "kind": "subscription",
    "name": access_keys.SUBSCRIPTION,
    "id": "sub-1",
    "api": "api-1",
}


class Stamp(unittest.TestCase):
    def test_a_missing_key_is_added(self):
        added = []
        found = access_keys.stamp([RECORD], "desk-key", lambda row: [], lambda row, key: added.append((row["id"], key)))
        self.assertEqual(found["id"], "sub-1")
        self.assertEqual(added, [("sub-1", "desk-key")])

    def test_a_key_already_there_is_left(self):
        added = []
        access_keys.stamp([RECORD], "desk-key", lambda row: [{"key": "desk-key"}], lambda row, key: added.append(key))
        self.assertEqual(added, [])

    def test_another_subscription_is_not_the_booking_desk(self):
        other = {**RECORD, "name": "ACME Hotels Loyalty Desk → ACME Hotels LLMs (Open)"}
        self.assertIsNone(access_keys.stamp([other], "desk-key", lambda row: [], lambda row, key: None))

    def test_a_paged_list_and_a_bare_list_both_yield_keys(self):
        self.assertEqual(access_keys.listed_keys({"data": [{"key": "one"}]}), ["one"])
        self.assertEqual(access_keys.listed_keys([{"apiKey": "two"}]), ["two"])
