"""Simulated study samples. Dates are counted from the clock the server is given."""

from datetime import timedelta


def build(today):
    """Two studies. One AURORA sample is inside three days of its stability date, and one consent is withdrawn."""

    def sample(sample_id, study, consent, days_left, location):
        return {
            "id": sample_id,
            "study": study,
            "consent": consent,
            "stableUntil": (today + timedelta(days=days_left)).isoformat(),
            "location": location,
            "simulated": True,
        }

    studies = {
        "aurora-1": {
            "id": "aurora-1",
            "name": "AURORA-1",
            "sponsor": "Northwind Research",
            "simulated": True,
        },
        "birch-2": {
            "id": "birch-2",
            "name": "BIRCH-2",
            "sponsor": "Birch Therapeutics",
            "simulated": True,
        },
    }
    samples = [
        sample("AUR-100", "aurora-1", "active", 2, "Freezer A"),
        sample("AUR-101", "aurora-1", "withdrawn", 20, "Freezer A"),
        sample("AUR-102", "aurora-1", "active", 20, "Freezer B"),
        sample("BIR-200", "birch-2", "active", 12, "Freezer C"),
    ]
    return {"asOf": today.isoformat(), "studies": studies, "samples": samples}
