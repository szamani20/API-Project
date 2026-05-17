"""Pydantic models for the LLM-powered Q&A endpoint."""
from pydantic import BaseModel, Field


class QuestionRequest(BaseModel):
    """Request body for POST /repos/{owner}/{name}/ask."""

    question: str = Field(min_length=1)


class AnswerResponse(BaseModel):
    """Response body echoing the question alongside the LLM's final answer."""

    question: str
    answer: str