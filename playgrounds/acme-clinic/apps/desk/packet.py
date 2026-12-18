"""Draft a prior-authorization packet from a chart and a payer rule."""

from datetime import date


def age_days(as_of, on):
    return (date.fromisoformat(as_of) - date.fromisoformat(on)).days


def draft(chart, rule):
    """Citations for the evidence on the chart, and each rule the chart does not meet."""
    ages = {}
    citations = []
    for item in chart["evidence"]:
        age = age_days(chart["asOf"], item["on"])
        ages[item["kind"]] = age
        citations.append({
            "kind": item["kind"],
            "source": item["source"],
            "on": item["on"],
            "ageDays": age,
        })
    gaps = []
    for need in rule["evidence"]:
        age = ages.get(need["kind"])
        if age is None or age > need["withinDays"]:
            gaps.append(need["label"])
    return {
        "patient": chart["patient"],
        "patientName": chart.get("patientName"),
        "order": chart["order"]["id"],
        "procedure": chart["order"]["name"],
        "payer": rule["payerName"],
        "ready": not gaps,
        "gaps": gaps,
        "citations": citations,
        "simulated": True,
    }
