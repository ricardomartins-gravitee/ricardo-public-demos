import json
import unittest

import llm


class FakeResponse:
    def __init__(self, payload):
        self._raw = json.dumps(payload).encode()

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class LlmTest(unittest.TestCase):
    def setUp(self):
        self._base = llm.LLM_BASE_URL
        llm.LLM_BASE_URL = "http://llm.test/specialty-underwriting/llm"

    def tearDown(self):
        llm.LLM_BASE_URL = self._base

    def test_answer_uses_pack_and_cites_document_ids(self):
        seen = {}

        def opener(request, timeout=0):
            seen["url"] = request.full_url
            body = json.loads(request.data.decode())
            seen["body"] = body
            return FakeResponse({
                "choices": [{
                    "message": {
                        "content": "MFA gap is in the broker note [broker] and SOC 2 extract [soc2]."
                    }
                }]
            })

        record = {
            "applicant": "Example Harbor Analytics",
            "status": "IN_REVIEW",
            "referral_note": "partial MFA",
            "attributes": {"mfa_coverage_band": "partial"},
            "quote_basis": {"requested_limit_usd": "5,000,000"},
            "documents": [
                {"id": "broker", "name": "Broker submission email.eml", "summary": "Flags MFA"},
                {"id": "soc2", "name": "SOC 2 Type II extract.pdf", "summary": "Exception list"},
            ],
            "agent_analysis": {
                "findings": [{"title": "MFA gap", "severity": "high", "detail": "VPN", "sources": ["broker"]}],
                "recommendation": "Hold or subjectivity",
            },
        }
        answered = llm.answer("What supports the MFA finding?", record, opener=opener)
        self.assertIn("/chat/completions", seen["url"])
        self.assertIn("specialty-underwriting/llm", seen["url"])
        self.assertIn("Underwriter question", seen["body"]["messages"][1]["content"])
        self.assertIn("MFA gap", answered["text"])
        self.assertEqual({item["id"] for item in answered["cited_documents"]}, {"broker", "soc2"})

    def test_empty_question_is_refused(self):
        with self.assertRaises(RuntimeError):
            llm.answer("  ", {"documents": []}, opener=lambda *args, **kwargs: FakeResponse({}))


if __name__ == "__main__":
    unittest.main()
