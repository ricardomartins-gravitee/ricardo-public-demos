"""Synthetic specialty submissions. One cyber record ships in v1.

A later line of business can be another record with the same fields. This store
does not choose a line, price a risk, or issue coverage.
"""

import threading

LINE_OF_BUSINESS = "CYBER"
IN_REVIEW = "IN_REVIEW"
READY_FOR_QUOTE = "READY_FOR_QUOTE"

_LOCK = threading.Lock()
_WRITES = 0
_RECORDS = {}


def _fixture():
    return {
        "submission_id": "CYB-001",
        "line_of_business": LINE_OF_BUSINESS,
        "status": IN_REVIEW,
        "applicant": "Example Harbor Analytics",
        "attributes": {
            "mfa_coverage_band": "partial",
            "backup_status": "immutable-daily",
            "edrvendor": "CrowdStrike",
            "employee_count_band": "250-500",
            "revenue_band_usd": "40m-60m",
        },
        "referral_note": (
            "Broker referral for cyber. Remote access still has only partial MFA. "
            "Please confirm controls before the account is cleared for quote."
        ),
        "documents": [
            {
                "id": "app",
                "name": "Harbor Analytics cyber application.pdf",
                "kind": "Application",
                "dated": "2026-11-12",
                "summary": "Signed application for primary cyber. Named insured Example Harbor Analytics Ltd.",
            },
            {
                "id": "broker",
                "name": "Broker submission email.eml",
                "kind": "Broker pack",
                "dated": "2026-11-14",
                "summary": "Cover note from Northbridge Specialty. Flags partial MFA on vendor VPN.",
            },
            {
                "id": "soc2",
                "name": "SOC 2 Type II extract.pdf",
                "kind": "Control evidence",
                "dated": "2026-09-30",
                "summary": "Excerpt only. Immutable backups confirmed. MFA exception on legacy remote access.",
            },
            {
                "id": "prior",
                "name": "Prior cyber declarations.pdf",
                "kind": "Prior terms",
                "dated": "2025-12-01",
                "summary": "Expiring limit 5m, retention 50k, no ransomware sublimit on expiring form.",
            },
        ],
        "agent_analysis": {
            "headline": "Briefing from the cyber review agent",
            "summary": (
                "I reviewed the broker pack and control evidence for Harbor Analytics. "
                "The account can move to quote after you accept the MFA gap, or you can "
                "hold for remediation. I cannot clear the account for quote myself."
            ),
            "findings": [
                {
                    "title": "MFA gap on remote access",
                    "severity": "high",
                    "sources": ["broker", "soc2"],
                    "detail": (
                        "Vendor VPN and two admin jump hosts still allow password-only access. "
                        "Matches the broker note and the SOC 2 exception list."
                    ),
                },
                {
                    "title": "Backups look strong",
                    "severity": "positive",
                    "sources": ["soc2"],
                    "detail": (
                        "Daily immutable backups are in place and tested quarterly. "
                        "No open findings on restore drills in the extract."
                    ),
                },
                {
                    "title": "EDR coverage is current",
                    "severity": "positive",
                    "sources": ["app"],
                    "detail": "CrowdStrike is deployed on endpoints and servers named in the application.",
                },
                {
                    "title": "Quote terms follow the expiring form",
                    "severity": "note",
                    "sources": ["prior", "app"],
                    "detail": (
                        "Requested limit and retention match prior declarations. "
                        "Application revenue band supports the same structure."
                    ),
                },
            ],
            "recommendation": (
                "If you clear for quote, carry a subjectivities note for MFA on all remote access "
                "within 30 days. Otherwise leave Needs review until the broker confirms remediation."
            ),
        },
        "quote_basis": {
            "product": "Primary cyber liability",
            "requested_limit_usd": "5,000,000",
            "requested_retention_usd": "50,000",
            "effective_date": "2026-12-15",
            "expiring_premium_usd": "84,000",
            "rating_notes": (
                "Indicative only. Built from the application revenue band, prior terms, "
                "and the agent control findings. Not a binder."
            ),
        },
        # Ownership label for the screen only. Authorization does not read it.
        "sponsor": {"label": "demo metadata", "name": "Example Desk"},
    }


def reset():
    """Restore the seeded record and the write counter. A second call changes nothing."""
    global _WRITES
    with _LOCK:
        _RECORDS.clear()
        _RECORDS[_fixture()["submission_id"]] = _fixture()
        _WRITES = 0
        return snapshot("CYB-001")


def snapshot(submission_id):
    row = _RECORDS.get(submission_id)
    if row is None:
        return None
    body = {key: value for key, value in row.items()}
    body["attributes"] = dict(row["attributes"])
    body["sponsor"] = dict(row["sponsor"])
    body["documents"] = [dict(item) for item in row["documents"]]
    body["agent_analysis"] = {
        **row["agent_analysis"],
        "findings": [dict(item) for item in row["agent_analysis"]["findings"]],
    }
    body["quote_basis"] = dict(row["quote_basis"])
    body["write_handler_calls"] = _WRITES
    return body


def observation():
    row = snapshot("CYB-001")
    return {
        "submission_id": row["submission_id"],
        "line_of_business": row["line_of_business"],
        "status": row["status"],
        "write_handler_calls": row["write_handler_calls"],
    }


def read_context(submission_id):
    with _LOCK:
        return snapshot(submission_id)


def mark_ready(submission_id):
    """The write handler. Callers that never reach this function leave the counter unchanged."""
    global _WRITES
    with _LOCK:
        row = _RECORDS.get(submission_id)
        if row is None:
            return None
        _WRITES += 1
        if row["status"] == IN_REVIEW:
            row["status"] = READY_FOR_QUOTE
        return snapshot(submission_id)


reset()
