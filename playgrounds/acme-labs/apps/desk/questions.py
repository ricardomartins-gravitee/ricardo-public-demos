"""Answers the sample desk gives from a study's sample list."""

AT_RISK_DAYS = 3


def at_risk(body):
    """Samples with active consent whose stability date is inside three days."""
    rows = [
        row for row in body["samples"]
        if row["consent"] == "active" and row["daysRemaining"] <= AT_RISK_DAYS
    ]
    return {
        "study": body["study"],
        "studyName": body.get("studyName"),
        "question": "stability",
        "samples": [_cite(row) for row in rows],
        "simulated": True,
    }


def held(body):
    """Samples that stay in storage because consent was withdrawn."""
    rows = [row for row in body["samples"] if row["consent"] == "withdrawn"]
    return {
        "study": body["study"],
        "studyName": body.get("studyName"),
        "question": "consent",
        "samples": [_cite(row) for row in rows],
        "simulated": True,
    }


def _cite(row):
    return {
        "id": row["id"],
        "consent": row["consent"],
        "daysRemaining": row["daysRemaining"],
        "location": row["location"],
        "stableUntil": row["stableUntil"],
    }
