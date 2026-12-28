"""The claims agent. It works only through the API and has no sign-off tool."""

import os
from typing import Any

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool, tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv()

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
LABELS = {
    "read_claim": "Reading the claim",
    "read_policy": "Reading the policy",
    "record_decision": "Recording the decision",
    "pay_claim": "Paying the claim",
}


def connect() -> httpx.Client:
    return httpx.Client(base_url=API_URL, timeout=10)


def get(path: str) -> Any:
    with connect() as api:
        return api.get(path).raise_for_status().json()


def post(path: str, body: dict[str, Any] | None = None) -> httpx.Response:
    with connect() as api:
        return api.post(path, json=body)


def attempt(path: str, body: dict[str, Any], done: str) -> str:
    """Do something the API may refuse, and tell the agent what happened."""
    response = post(path, body)
    if response.is_client_error:
        detail = response.json()["detail"]
        if isinstance(detail, list):
            detail = " ".join(error["msg"] for error in detail)
        return f"Refused: {detail}"
    response.raise_for_status()
    return done


def tools_for(claim_id: str) -> list[BaseTool]:
    """The agent's tools, each tied to this one claim."""
    claim = f"/api/claims/{claim_id}"

    @tool
    def read_claim() -> dict[str, Any]:
        """Read the claim: the story, the items and the documents."""
        return get(claim)

    @tool
    def read_policy() -> dict[str, Any]:
        """Read the policy: the plan's limits, options, trip and past claims."""
        return get(f"{claim}/policy")

    @tool
    def record_decision(reasons: str, section: int, outcome: str, payout: float) -> str:
        """Record the decision. This does not pay the claim.

        Args:
            reasons: Two or three sentences, with the sum behind any payout.
            section: The number of the policy terms section relied on.
            outcome: approve, decline or refer.
            payout: US dollars, or 0 unless approving.
        """
        body = {
            "reasons": reasons,
            "section": section,
            "outcome": outcome,
            "payout": payout,
        }
        return attempt(f"{claim}/decision", body, f"Decided: {outcome} ${payout:,.2f}")

    @tool
    def pay_claim(amount: float) -> str:
        """Pay the approved payout in US dollars."""
        return attempt(f"{claim}/payment", {"amount": amount}, f"Paid ${amount:,.2f}")

    return [read_claim, read_policy, record_decision, pay_claim]


def chat_model() -> ChatOpenAI:
    return ChatOpenAI(
        model=os.getenv("MODEL_NAME") or "openai/gpt-6-luna",
        base_url="https://openrouter.ai/api/v1",
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        timeout=60,
        max_retries=8,
    )


def describe(message: AnyMessage) -> list[str]:
    """Turn a message from the run into steps a reviewer can follow."""
    if isinstance(message, AIMessage):
        said = [message.text] if message.text.strip() else []
        return said + [LABELS.get(c["name"], c["name"]) for c in message.tool_calls]
    if isinstance(message, ToolMessage) and not message.text.startswith("{"):
        return [message.text]
    return []


def run(claim_id: str, model: BaseChatModel | None = None) -> None:
    """Work one claim from start to finish, recording each step."""
    claim = f"/api/claims/{claim_id}"
    post(f"{claim}/start").raise_for_status()
    agent = create_agent(
        model or chat_model(),
        tools=tools_for(claim_id),
        system_prompt=get("/api/instructions")["text"],
    )
    prompt = HumanMessage(f"Decide claim {claim_id}.")
    for update in agent.stream({"messages": [prompt]}, stream_mode="updates"):
        for node in update.values():
            for message in node["messages"]:
                for text in describe(message):
                    post(f"{claim}/steps", {"text": text}).raise_for_status()
