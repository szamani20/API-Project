"""Drive the OpenAI Responses tool-calling loop and return the final answer."""
import json

from sqlalchemy.orm import Session

from app.services.openai_client import OpenAIBundle
from app.services.repo_service import RepoService
from app.tools.registry import (
    ToolContext,
    execute_tool,
    get_openai_tool_definitions,
)


class ToolCallService:
    """Runs a bounded tool-calling loop against the Responses API."""

    def __init__(
        self,
        repo_service: RepoService,
        openai_bundle: OpenAIBundle,
        system_prompt: str,
        max_iterations: int = 5,
    ) -> None:
        """Store collaborators, the system prompt, and the loop iteration cap."""
        self._repos = repo_service
        self._openai = openai_bundle
        self._system_prompt = system_prompt
        self._max_iterations = max_iterations

    def answer(
        self, session: Session, owner: str, name: str, question: str
    ) -> str:
        """Ensure the repo is cached, run the tool loop, and return the answer."""
        self._repos.get_repository(session, owner, name)
        ctx = ToolContext(
            session=session, service=self._repos, owner=owner, name=name
        )
        input_items: list[dict] = [
            {
                "role": "user",
                "content": f"Repository: {owner}/{name}\nQuestion: {question}",
            }
        ]
        tools = get_openai_tool_definitions()
        for _ in range(self._max_iterations):
            response = self._openai.client.responses.create(
                model=self._openai.tool_call_model,
                instructions=self._system_prompt,
                input=input_items,
                tools=tools,
            )
            function_calls = [
                item for item in response.output if item.type == "function_call"
            ]
            if not function_calls:
                return response.output_text or ""
            for item in response.output:
                input_items.append(item.model_dump())
            for call in function_calls:
                try:
                    args = json.loads(call.arguments or "{}")
                    payload = json.dumps(execute_tool(call.name, args, ctx), default=str)
                except Exception as exc:
                    payload = json.dumps({"error": str(exc)})
                input_items.append(
                    {
                        "type": "function_call_output",
                        "call_id": call.call_id,
                        "output": payload,
                    }
                )
        return (
            "I couldn't reach a final answer within the allowed number of tool "
            "calls. Try asking a more specific question."
        )