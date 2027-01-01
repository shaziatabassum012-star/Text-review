"""A review of the invented paper in conftest.py, as Claude would return it."""

REVIEW = {
    "paper_title": "Effect of blue light on <seedling> height",
    "summary": [
        {
            "title": "Shorter under blue light",
            "explanation": "Seedlings grew less under blue light.",
            "basis": "stated",
            "evidence": [
                {"passage_id": "p2-1", "quote": "Mean height was 4.2 cm under blue light"}
            ],
            "figures": [
                {"label": "Figure 1", "page": 2, "reading": "The bars do not overlap."},
                {"label": "Figure 7", "page": 2, "reading": "There is no such figure."},
            ],
        }
    ],
    "strengths": [],
    "weaknesses": [
        {
            "title": "Not randomised",
            "explanation": "Tray position may affect growth.",
            "basis": "inferred",
            "severity": "major",
            "evidence": [{"passage_id": "p1-1", "quote": "blue or white light by tray position"}],
            "figures": [],
        },
        {
            "title": "Invented problem",
            "explanation": "This is not in the paper.",
            "basis": "stated",
            "severity": "minor",
            "evidence": [{"passage_id": "p1-1", "quote": "seedlings were grown on the moon"}],
            "figures": [],
        },
    ],
    "methods_checks": [],
    "statistics_checks": [],
    "recommendation": {
        "decision": "major_revision",
        "confidence": "medium",
        "rationale": "See above.",
    },
}
