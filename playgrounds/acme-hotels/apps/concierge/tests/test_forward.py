"""The concierge keeps the guest's bearer and does not read any other header."""

import json
import unittest

import forward_subject_token as forward


class SubjectToken(unittest.TestCase):
    def test_a_bearer_is_the_token(self):
        self.assertEqual(forward.subject_token("Bearer guest-token"), "guest-token")

    def test_the_scheme_is_case_insensitive(self):
        self.assertEqual(forward.subject_token("bearer guest-token"), "guest-token")

    def test_a_desk_tool_names_that_desk(self):
        self.assertEqual(forward.speaker_of("ask_booking_desk"), "booking")
        self.assertEqual(forward.speaker_of("ask_loyalty_desk"), "loyalty")
        self.assertEqual(forward.speaker_of(None), "concierge")

    def test_a_reply_starts_with_the_speaker_the_website_reads(self):
        self.assertTrue(forward.mark("booking", "Le Chateau").startswith("[[acme-agent:booking]]\n"))

    def test_a_booking_confirmation_is_kept_from_the_tool_result(self):
        line = "Booked: deluxe at Le Château Paris, 2027-03-12 to 2027-03-15."
        payload = json.dumps({"content": [{"type": "text", "text": line}], "isError": False})
        self.assertEqual(forward.confirmation_of([{"role": "tool", "content": payload}]), line)
        refused = "A guest cannot see who is in tonight."
        self.assertEqual(forward.confirmation_of([{"role": "tool", "content": refused}]), refused)
        denied = "You don't have permission. Sign in to see your bookings."
        self.assertEqual(forward.confirmation_of([{"role": "tool", "content": denied}]), denied)
        self.assertIsNone(forward.confirmation_of([{"role": "tool", "content": "Two hotels in Paris."}]))
        temporary = "I'm sorry, I'm unable to access your bookings at this moment."
        self.assertIsNone(forward.confirmation_of([{"role": "tool", "content": temporary}]))

    def test_a_missing_or_other_header_is_none(self):
        self.assertIsNone(forward.subject_token(None))
        self.assertIsNone(forward.subject_token(""))
        self.assertIsNone(forward.subject_token("Basic guest-token"))
        self.assertIsNone(forward.subject_token("Bearer "))


if __name__ == "__main__":
    unittest.main()
