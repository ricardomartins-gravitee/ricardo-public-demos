"""The two stories of lesson 7. No other test holds the sentence a transfer leaves in the chat, or a staff question that is
refused while lesson 4's step is off."""

import unittest

import commands
import stories
from mcp_rpc import McpReply
from tests.base import AppCase
from tests.fakes import bearer_claims


def reply(status: int, body: dict) -> McpReply:
    return McpReply(status, body, 12, "tx-1", "req-1")


class TheSentence(unittest.TestCase):
    def test_a_transfer_that_went_through_is_one_sentence_from_the_request(self):
        arguments = {"from_account": "ACC-1001", "to_account": "ACC-1002", "amount": 50}
        body = {"jsonrpc": "2.0", "id": 1, "result": {"isError": False, "structuredContent": {"confirmation_id": "TRF-000009"}}}
        self.assertEqual(stories.said(reply(200, body), arguments),
                         ("Moved EUR 50 from ACC-1001 to ACC-1002.", "ok", "The toolkit answered."))

    def test_a_whole_amount_that_arrived_as_a_decimal_is_said_without_it(self):
        self.assertEqual(stories.sentence({"from_account": "ACC-1001", "to_account": "ACC-1002", "amount": 50.0}),
                         "Moved EUR 50 from ACC-1001 to ACC-1002.")

    def test_a_call_the_toolkit_is_still_holding_says_it_is_waiting(self):
        body = {"jsonrpc": "2.0", "id": 1, "result": {"isError": True, "content": [{"type": "text", "text": "Waiting for approval"}]}}
        answer, outcome, detail = stories.said(reply(200, body), {"from_account": "ACC-1001", "to_account": "ACC-1002", "amount": 50})
        self.assertEqual((answer, outcome, detail), (stories.WAITING, "ok", stories.WAITING))


class TheStories(AppCase):
    async def asked(self, command: str) -> dict:
        await self.sign_in(commands.COMMANDS[command].persona)
        response = await self.http.post(f"/api/commands/{command}/run", json={})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    async def test_asking_for_a_balance_goes_to_ace(self):
        out = await self.asked("ask-my-balance")
        self.assertEqual(out["answer"], "Your balance is EUR 4,820.55.")
        self.assertEqual(self.world.ace.log[0]["text"], "What is the balance of ACC-1001?")
        self.assertEqual(self.world.mcp.toolkit_log, [])

    async def test_moving_money_is_a_sentence_in_the_thread_from_the_toolkit_and_ace_is_not_asked(self):
        out = await self.asked("move-eur-50")
        self.assertEqual(out["answer"], "Moved EUR 50 from ACC-1001 to ACC-1002.")
        (row,) = out["rows"]
        self.assertEqual((row["title"], row["system"], row["status"], row["evidence"]),
                         ("Alice called transfer_funds", "Toolkit", 200, []))
        (call,) = self.world.mcp.toolkit_log
        self.assertEqual(call["params"]["arguments"], {"from_account": "ACC-1001", "to_account": "ACC-1002", "amount": 50})
        claims = bearer_claims(call["authorization"])
        self.assertEqual((claims["username"], claims.get("act")), ("alice@acme-bank.test", None))
        self.assertEqual((self.world.ace.log, self.world.mcp.log), ([], []))

    async def test_a_transfer_the_toolkit_is_holding_says_so_in_the_thread(self):
        self.world.mcp.hold_transfer = True
        out = await self.asked("move-eur-50")
        self.assertEqual(out["answer"], "Waiting for a person to approve this transfer.")
        self.assertEqual(out["rows"][0]["system"], "Toolkit")

    async def test_a_staff_question_about_another_customer_is_refused_while_the_lesson_step_is_off(self):
        self.world.controls.pep = False
        out = await self.asked("staff-other-account")
        self.assertEqual(out["answer"], "I cannot show the accounts of another customer.")
        refused = next(row for row in out["rows"] if row["title"] == "Ace called list_accounts")
        self.assertEqual((refused["status"], refused["tone"]), (403, "deny"))
        self.assertEqual(bearer_claims(self.world.ace.log[0]["authorization"])["role"], "staff")
