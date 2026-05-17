"""Pydantic models and JSON schema for the LLM-powered summary endpoint."""
from typing import Any

from pydantic import BaseModel


class Evidence(BaseModel):
    """A single citation linking an input metric to a narrative point."""

    metric: str
    value: str
    relevance: str


class SummaryReport(BaseModel):
    """Structured narrative report produced by the summary endpoint."""

    narrative: str
    root_cause_hypothesis: str | None
    confidence: float
    evidence: list[Evidence]


# Strict JSON Schema mirroring SummaryReport, used as `text.format` in the
# Responses API call. Every property is required, optional fields use a
# nullable type, and `additionalProperties` is closed — these are the
# constraints the Responses API enforces in strict mode.
SUMMARY_REPORT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "narrative": {
            "type": "string",
            "description": "2-5 sentences explaining what is interesting or unusual.",
        },
        "root_cause_hypothesis": {
            "type": ["string", "null"],
            "description": "Plausible cause for the pattern; null if unsupported.",
        },
        "confidence": {
            "type": "number",
            "description": "Confidence between 0.0 and 1.0.",
        },
        "evidence": {
            "type": "array",
            "description": "Citations linking input numbers to the narrative.",
            "items": {
                "type": "object",
                "properties": {
                    "metric": {"type": "string"},
                    "value": {"type": "string"},
                    "relevance": {"type": "string"},
                },
                "required": ["metric", "value", "relevance"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["narrative", "root_cause_hypothesis", "confidence", "evidence"],
    "additionalProperties": False,
}