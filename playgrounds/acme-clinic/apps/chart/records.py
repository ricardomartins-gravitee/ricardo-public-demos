"""Simulated clinic chart. Dates are counted from the clock the server is given."""

from datetime import date, timedelta


def build(today):
    """Two patients, one payer rule, and the notes that support or miss it."""
    exam = (today - timedelta(days=10)).isoformat()
    therapy = (today - timedelta(days=40)).isoformat()
    released_on = (today - timedelta(days=20)).isoformat()
    as_of = today.isoformat()
    patients = {
        "maya-chen": {
            "id": "maya-chen",
            "name": "Maya Chen",
            "mrn": "MC-10421",
            "payer": "northwind",
            "simulated": True,
        },
        "owen-brooks": {
            "id": "owen-brooks",
            "name": "Owen Brooks",
            "mrn": "OB-22810",
            "payer": "northwind",
            "simulated": True,
        },
    }
    orders = {
        "maya-chen": {
            "id": "ORD-1042",
            "patient": "maya-chen",
            "procedure": "73721",
            "name": "MRI knee, left",
            "payer": "northwind",
        },
        "owen-brooks": {
            "id": "ORD-1048",
            "patient": "owen-brooks",
            "procedure": "73721",
            "name": "MRI knee, left",
            "payer": "northwind",
        },
    }
    charts = {
        "maya-chen": {
            "notes": [
                {"id": "note-exam-maya", "on": exam, "text": "Left knee exam. Swelling after the stairs. No locking."},
                {"id": "note-therapy-maya", "on": therapy, "text": "Completed six weeks of physical therapy for the left knee."},
            ],
            "evidence": [
                {"kind": "physical-exam", "on": exam, "source": "note-exam-maya"},
                {"kind": "conservative-therapy", "on": therapy, "source": "note-therapy-maya"},
            ],
        },
        "owen-brooks": {
            "notes": [
                {"id": "note-exam-owen", "on": exam, "text": "Left knee exam. Pain on the medial side."},
            ],
            "evidence": [
                {"kind": "physical-exam", "on": exam, "source": "note-exam-owen"},
            ],
        },
    }
    results = {
        "maya-chen": [
            {
                "id": "RES-20",
                "name": "Complete blood count",
                "on": released_on,
                "released": True,
                "summary": "Within the reference range.",
            },
            {
                "id": "RES-21",
                "name": "Prior knee MRI",
                "on": therapy,
                "released": False,
                "summary": "Held for the ordering clinician.",
            },
        ],
        "owen-brooks": [
            {
                "id": "RES-30",
                "name": "Complete blood count",
                "on": released_on,
                "released": False,
                "summary": "Held for the ordering clinician.",
            },
        ],
    }
    rule = {
        "payer": "northwind",
        "payerName": "Northwind Health",
        "procedure": "73721",
        "name": "MRI knee",
        "evidence": [
            {"kind": "physical-exam", "withinDays": 30, "label": "A physical exam in the last 30 days"},
            {"kind": "conservative-therapy", "withinDays": 90, "label": "Conservative therapy in the last 90 days"},
        ],
    }
    return {
        "asOf": as_of,
        "patients": patients,
        "orders": orders,
        "charts": charts,
        "results": results,
        "rules": {("northwind", "73721"): rule},
    }
