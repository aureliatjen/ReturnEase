"""Haystack orchestration for ReturnEase, using the existing Gemini REST adapter."""
import os
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Callable

os.environ["HAYSTACK_TELEMETRY_ENABLED"] = "false"
os.environ["HAYSTACK_AUTO_TRACE_ENABLED"] = "false"

import httpx
from fastapi import HTTPException
from haystack import Pipeline, component
from haystack.components.agents import Agent
from haystack.dataclasses import ChatMessage, ToolCall
from haystack.tools import Tool, tool
from pymongo.errors import PyMongoError

from . import agent as logic


def _discard(snapshot):
    """Failed runs must not leave user messages or case records on disk."""
    return None


def _run(component_instance, **kwargs):
    """Preserve the API's error handling through nested Haystack exceptions."""
    try:
        return component_instance.run(snapshot_callback=_discard, **kwargs)
    except Exception as error:
        seen = set()
        cause = error
        while cause is not None and id(cause) not in seen:
            seen.add(id(cause))
            if isinstance(cause, (HTTPException, PyMongoError, httpx.HTTPError)):
                raise cause from None
            cause = cause.__cause__ or cause.__context__
        raise HTTPException(500, "Haystack workflow failed. Check case history before retrying a save.") from None


@component
class PolicyRetriever:
    """Use the existing MiniLM/Chroma search and TF-IDF reranking."""

    def __init__(self, search, claim=None):
        self.search = search
        self.claim = claim

    @component.output_types(documents=list[dict])
    def run(self, query: str):
        # For a claim, merge a second top-three search based on the return reason.
        documents = logic.retrieve(self.search, query, self.claim)
        return {"documents": documents}


@component
class GroundedAnswer:
    """Generate with the original question, then validate references and drafts."""

    def __init__(self, live, claim=None, prediction=None):
        self.live, self.claim, self.prediction = live, claim, prediction

    @component.output_types(response=dict)
    def run(self, question: str, documents: list[dict]):
        if not documents:
            raise HTTPException(503, "No policy passages available. Check the policy collection.")
        return {"response": logic.resolve(question, documents, self.live, self.claim, self.prediction)}


def run_policy(search, question, *, live=None, query=None, claim=None, prediction=None):
    """None = retrieval only. False = local extract. True = grounded Gemini answer."""
    pipeline = Pipeline()
    pipeline.add_component("retriever", PolicyRetriever(search, claim))
    data = {"retriever": {"query": query or question}}
    if live is None:
        return _run(pipeline, data=data)["retriever"]["documents"]
    pipeline.add_component("answer", GroundedAnswer(live, claim, prediction))
    pipeline.connect("retriever.documents", "answer.documents")
    data["answer"] = {"question": question}
    return _run(pipeline, data=data)["answer"]["response"]


@component
class GeminiPlanAdapter:
    """Translate Gemini's validated JSON plan into sequential Haystack calls.

    One planning request per investigation. A separate grounded generation runs
    inside policy_search only if needed. Offline runs use the local rules.
    """

    def __init__(self, request, live, result):
        self.request, self.live, self.result = request, live, result
        self.plan = None

    @component.output_types(replies=list[ChatMessage])
    def run(self, messages: list[ChatMessage], tools: list[Tool]):
        if self.plan is None:
            selected, self.query, planner = logic.plan(self.request, self.live)
            available = {t.name for t in tools}
            if not set(selected) <= available:
                raise HTTPException(502, "Invalid tool selection.")
            # The grounded answer needs the score first. A write must be last.
            self.plan = [name for name in ("predict_api", "policy_search", "create_case")
                         if name in selected]
            self.result.update(planner=planner, engine=planner)

        completed = [reply.origin.tool_name for message in messages for reply in message.tool_call_results]
        if completed != self.plan[:len(completed)]:
            raise HTTPException(502, "Unexpected tool sequence.")
        if len(completed) == len(self.plan):
            return {"replies": [ChatMessage.from_assistant(text=self.result["answer"])]}
        name = self.plan[len(completed)]
        args = {"query": self.query} if name == "policy_search" else {}
        call = ToolCall(tool_name=name, arguments=args, id=f"step-{len(completed) + 1}")
        return {"replies": [ChatMessage.from_assistant(tool_calls=[call])]}


@dataclass
class Investigation:
    request: object
    live: bool
    search: object
    save_ticket: Callable
    result: dict


# Haystack 2.31.1 copies the invoking context into its tool worker. Neither
# form data nor permission to save is an argument the model can supply.
_current: ContextVar[Investigation] = ContextVar("returnease_investigation")


@tool(description=logic.CATALOGUE["predict_api"])
def predict_api() -> str:
    state = _current.get()
    req, result = state.request, state.result
    if req.claim is None:
        raise HTTPException(422, "Supply a claim for scoring.")
    prediction = logic.prediction_tool(req.claim)
    result.update(prediction=prediction, internal_action=logic.route(prediction, req.claim),
                  human_review=True,
                  answer="See the score and its contributing factors. Verify the evidence before acting.")
    result["tools"].append("predict_api")
    return prediction["predicted_class"]


@tool(description=logic.CATALOGUE["policy_search"])
def policy_search(query: str) -> str:
    """Search eBay policies using the validated query and available score."""
    state = _current.get()
    req, result, live = state.request, state.result, state.live
    prediction = result.get("prediction")
    response = run_policy(state.search, req.question, live=live, query=query,
                          claim=req.claim if prediction else None, prediction=prediction)
    result.update(response)
    result["tools"].extend(["policy_search", "hosted_answer" if live else "local_extract"])
    if result.get("draft"):
        result["tools"].append("review_template")
    return response["answer"]


@tool(description=logic.CATALOGUE["create_case"])
def create_case() -> str:
    state = _current.get()
    req, result = state.request, state.result
    if not (req.save and req.claim and "prediction" in result and "policy_search" in result["tools"]):
        raise HTTPException(422, "Saving requires permission, a score and a policy search.")
    if "create_case" in result["tools"]:
        raise HTTPException(409, "This run has already requested a save.")
    result["tools"].append("create_case")
    result["ticket_id"] = state.save_ticket(req, result)
    return result["ticket_id"]


def run_agent(req, live, search, save_ticket):
    """Bind validated form data and save permission to this request only."""
    if req.save and req.claim is None:
        raise HTTPException(422, "Provide claim details before creating a case.")
    result = dict(tools=[], answer="Please provide the missing claim details or clarify your question.",
                  citations=[], draft="")

    agent = Agent(
        chat_generator=GeminiPlanAdapter(req, live, result),
        tools=[predict_api, policy_search] + ([create_case] if req.save else []),
        exit_conditions=["text"], max_agent_steps=5,
        raise_on_tool_invocation_failure=True,
        tool_invoker_kwargs={"max_workers": 1},
    )
    token = _current.set(Investigation(req, live, search, save_ticket, result))
    try:
        run = _run(agent, messages=[ChatMessage.from_user(req.question)])
    finally:
        _current.reset(token)
    result["answer"] = run["last_message"].text
    return result
