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
        found, placed = access_keys.stamp([RECORD], "desk-key", lambda row: [], lambda row, key: added.append((row["id"], key)))
        self.assertEqual(found["id"], "sub-1")
        self.assertTrue(placed)
        self.assertEqual(added, [("sub-1", "desk-key")])

    def test_a_key_already_there_is_left(self):
        added = []
        found, placed = access_keys.stamp(
            [RECORD], "desk-key", lambda row: [{"key": "desk-key"}], lambda row, key: added.append(key))
        self.assertEqual(found["id"], "sub-1")
        self.assertTrue(placed)
        self.assertEqual(added, [])

    def test_a_write_the_platform_does_not_allow_keeps_the_subscription(self):
        found, placed = access_keys.stamp([RECORD], "desk-key", lambda row: [], lambda row, key: False)
        self.assertEqual(found["id"], "sub-1")
        self.assertFalse(placed)

    def test_the_key_is_renewed_and_not_posted_to_the_collection(self):
        self.assertEqual(access_keys.key_write("api-1", "sub-1"), "/apis/api-1/subscriptions/sub-1/api-keys/_renew")

    def test_the_loyalty_desk_subscription_receives_its_own_key(self):
        loyalty = {**RECORD, "name": access_keys.LOYALTY_SUBSCRIPTION, "id": "sub-2"}
        added = []
        found, placed = access_keys.stamp(
            [RECORD, loyalty], "loyalty-key", lambda row: [], lambda row, key: added.append((row["id"], key)),
            name=access_keys.LOYALTY_SUBSCRIPTION)
        self.assertEqual(found["id"], "sub-2")
        self.assertTrue(placed)
        self.assertEqual(added, [("sub-2", "loyalty-key")])

    def test_another_subscription_is_not_the_booking_desk(self):
        other = {**RECORD, "name": "ACME Hotels Loyalty Desk → ACME Hotels LLMs (Open)"}
        found, placed = access_keys.stamp([other], "desk-key", lambda row: [], lambda row, key: None)
        self.assertIsNone(found)
        self.assertFalse(placed)

    def test_a_paged_list_and_a_bare_list_both_yield_keys(self):
        self.assertEqual(access_keys.listed_keys({"data": [{"key": "one"}]}), ["one"])
        self.assertEqual(access_keys.listed_keys([{"apiKey": "two"}]), ["two"])
