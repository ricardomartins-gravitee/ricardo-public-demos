"""Ask the local model through the Gravitee LLM proxy. Same shape as ACME Hotels."""

import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "").rstrip("/")
LLM_MODEL = os.environ.get("LLM_MODEL", "ollama:gemma4:12b")
LLM_TIMEOUT = int(os.environ.get("LLM_TIMEOUT", "120"))
THINKING = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def model_text(payload):
    if not isinstance(payload, dict):
        return ""
    choices = payload.get("choices") or []
    if not choices or not isinstance(choices[0], dict):
        return ""
    message = choices[0].get("message") or {}
    text = message.get("content") if isinstance(message, dict) else ""
    if not isinstance(text, str):
        return ""
    return THINKING.sub("", text).strip()


def _brief(record):
    docs = []
    for item in record.get("documents") or []:
        docs.append(
            f"- [{item.get('id')}] {item.get('name')}: {item.get('summary')}"
        )
    findings = []
    for item in (record.get("agent_analysis") or {}).get("findings") or []:
        sources = ", ".join(item.get("sources") or []) or "none"
        findings.append(
            f"- {item.get('title')} ({item.get('severity')}): {item.get('detail')} "
            f"[sources: {sources}]"
        )
    basis = record.get("quote_basis") or {}
    controls = record.get("attributes") or {}
    return (
        f"Applicant: {record.get('applicant')}\n"
        f"Status: {record.get('status')}\n"
        f"Broker note: {record.get('referral_note')}\n"
        f"Controls: {json.dumps(controls)}\n"
        f"Quote basis: {json.dumps(basis)}\n"
        f"Documents:\n" + "\n".join(docs) + "\n"
        f"Findings:\n" + "\n".join(findings) + "\n"
        f"Recommendation: {(record.get('agent_analysis') or {}).get('recommendation')}"
    )


def answer(question, record, opener=urlopen):
    """Answer from the pack only. Cite document ids when a finding rests on them."""
    if not question or not str(question).strip():
        raise RuntimeError("Ask with a question.")
    if not LLM_BASE_URL:
        raise RuntimeError("LLM_BASE_URL is not set")
    if not isinstance(record, dict):
        raise RuntimeError("submission context is missing")
    payload = {
        "model": LLM_MODEL,
        "temperature": 0.2,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are the cyber review agent on a specialty underwriting desk. "
                    "Answer only from the submission pack below. "
                    "When you rely on a document, name it and its id in brackets, for example [soc2]. "
                    "If the pack does not say, say you do not have that in the pack. "
                    "Do not clear the account for quote. Keep answers under 120 words."
                ),
            },
            {
                "role": "user",
                "content": (
                    "Submission pack:\n"
                    f"{_brief(record)}\n\n"
                    f"Underwriter question: {question.strip()}"
                ),
            },
        ],
    }
    request = Request(
        LLM_BASE_URL + "/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with opener(request, timeout=LLM_TIMEOUT) as response:
            text = model_text(json.loads(response.read().decode() or "{}"))
    except HTTPError as error:
        detail = error.read().decode(errors="replace")
        raise RuntimeError(f"The model refused the question ({error.code}): {detail[:200]}") from None
    except (URLError, json.JSONDecodeError, TimeoutError) as error:
        raise RuntimeError(f"The model could not be reached: {error}") from None
    if not text:
        raise RuntimeError("The model returned no answer")
    cited = []
    for item in record.get("documents") or []:
        doc_id = item.get("id") or ""
        name = item.get("name") or ""
        if doc_id and (f"[{doc_id}]" in text or doc_id in text):
            cited.append({"id": doc_id, "name": name})
        elif name and name in text:
            cited.append({"id": doc_id, "name": name})
    return {"text": text, "cited_documents": cited, "model": LLM_MODEL}
