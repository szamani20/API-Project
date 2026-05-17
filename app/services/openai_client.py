"""Container bundling the configured OpenAI client with per-endpoint models."""
from dataclasses import dataclass

from openai import OpenAI


@dataclass(frozen=True)
class OpenAIBundle:
    """Holds the OpenAI SDK client and the model names used by each LLM endpoint."""

    client: OpenAI
    summary_model: str
    tool_call_model: str