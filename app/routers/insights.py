"""LLM-powered endpoints: narrative summary and tool-calling Q&A."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.deps import get_summary_service, get_tool_call_service
from app.models.summary import SummaryReport
from app.models.tool_call import AnswerResponse, QuestionRequest
from app.services.summary_service import SummaryService
from app.services.tool_call_service import ToolCallService

router = APIRouter(prefix="/repos", tags=["insights"])


@router.get("/{owner}/{name}/summary", response_model=SummaryReport)
def get_repository_summary(
    owner: str,
    name: str,
    session: Session = Depends(get_session),
    service: SummaryService = Depends(get_summary_service),
) -> SummaryReport:
    """Return an LLM-generated narrative report over the repository's activity."""
    return service.generate(session, owner, name)


@router.post("/{owner}/{name}/ask", response_model=AnswerResponse)
def ask_repository_question(
    owner: str,
    name: str,
    payload: QuestionRequest,
    session: Session = Depends(get_session),
    service: ToolCallService = Depends(get_tool_call_service),
) -> AnswerResponse:
    """Answer a natural-language question about the repository using tool calls."""
    answer = service.answer(session, owner, name, payload.question)
    return AnswerResponse(question=payload.question, answer=answer)