"""The shape of a review."""

from typing import Literal

from pydantic import BaseModel, Field


class Evidence(BaseModel):
    passage_id: str = Field(description="ID of the passage the quote comes from, such as p3-2")
    quote: str = Field(description="Words copied exactly from that passage, about 5 to 40 words")


class FigureReading(BaseModel):
    label: str = Field(description="The figure or table as the paper names it, such as Fig. 4")
    page: int = Field(description="Number of the page image it was seen on")
    reading: str = Field(description="What the figure or table shows, with the values relied on")


class Point(BaseModel):
    title: str = Field(description="The point in a few words")
    explanation: str = Field(
        description="One to three sentences on what was found and why it matters"
    )
    basis: Literal["stated", "inferred", "not_found"] = Field(
        description=(
            "stated: the quoted text says this directly. "
            "inferred: a judgement that goes beyond the quoted text. "
            "not_found: something the paper should report but the text does not contain; "
            "quote the passage where it would be expected."
        )
    )
    evidence: list[Evidence] = Field(description="One to three quotes that support the point")
    figures: list[FigureReading] = Field(
        description="What was seen in a figure or table, if the point rests on it; otherwise empty"
    )


class Weakness(Point):
    severity: Literal["major", "minor"] = Field(
        description="major: could change the conclusions. minor: would not."
    )


class Check(Point):
    result: Literal["ok", "concern", "unclear"] = Field(
        description="unclear: the text does not give enough detail to judge"
    )


class Recommendation(BaseModel):
    decision: Literal["accept", "minor_revision", "major_revision", "reject"]
    confidence: Literal["low", "medium", "high"]
    rationale: str = Field(description="Two to four sentences that rest on the points above")


class Review(BaseModel):
    paper_title: str
    summary: list[Point] = Field(
        description="Three to five points: the question, the approach, the main findings"
    )
    strengths: list[Point]
    weaknesses: list[Weakness]
    methods_checks: list[Check] = Field(
        description="Design, controls, sampling, bias, reproducibility, data availability"
    )
    statistics_checks: list[Check] = Field(
        description="Sample size, choice of test, assumptions, multiple comparisons, uncertainty"
    )
    recommendation: Recommendation


SECTIONS = ("summary", "strengths", "weaknesses", "methods_checks", "statistics_checks")
