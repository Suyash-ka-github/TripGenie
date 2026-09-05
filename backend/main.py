"""HTTP API that exposes the existing checkpointed LangGraph trip workflow."""

from typing import Any
from uuid import uuid4
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from langgraph.types import Command
from dotenv import load_dotenv

# Match the existing CLI behaviour so keys in the repository's .env are
# available before any LLM/search client is imported through graph.py.
load_dotenv(Path(__file__).with_name(".env"))

from backend.graph import graph
from backend.state import new_trip_state


app = FastAPI(title="Trip Planner API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class StartTripRequest(BaseModel):
    prompt: str


class ResumeTripRequest(BaseModel):
    answer: str


def _config(thread_id: str) -> dict[str, dict[str, str]]:
    return {"configurable": {"thread_id": thread_id}}


def _question_from_result(result: dict[str, Any]) -> str | None:
    """Read the public question from the first LangGraph interrupt safely."""
    interrupts = result.get("__interrupt__")
    if not interrupts:
        return None

    try:
        payload = interrupts[0].value
        question = payload.get("question") if isinstance(payload, dict) else None
    except (AttributeError, IndexError, TypeError):
        return None

    return question if isinstance(question, str) and question.strip() else None


def _api_result(result: dict[str, Any], thread_id: str) -> dict[str, Any]:
    question = _question_from_result(result)
    if result.get("__interrupt__"):
        if not question:
            raise HTTPException(
                status_code=500,
                detail="The planner paused, but did not provide a usable question.",
            )
        return {"status": "interrupted", "thread_id": thread_id, "question": question}

    itinerary = result.get("final_itinerary")
    if not isinstance(itinerary, dict):
        raise HTTPException(
            status_code=500,
            detail="The planner finished without a valid itinerary.",
        )
    return {"status": "completed", "thread_id": thread_id, "itinerary": itinerary}


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/trips")
async def start_trip(request: StartTripRequest) -> dict[str, Any]:
    prompt = request.prompt.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Please describe the trip you want to plan.")

    thread_id = str(uuid4())
    try:
        result = await run_in_threadpool(graph.invoke, new_trip_state(prompt), _config(thread_id))
        return _api_result(result, thread_id)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail="The trip planner could not start. Please try again.") from exc


@app.post("/api/trips/{thread_id}/resume")
async def resume_trip(thread_id: str, request: ResumeTripRequest) -> dict[str, Any]:
    answer = request.answer.strip()
    if not answer:
        raise HTTPException(status_code=400, detail="Please enter an answer before continuing.")

    try:
        result = await run_in_threadpool(
            graph.invoke, Command(resume=answer), _config(thread_id)
        )
        return _api_result(result, thread_id)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail="The trip planner could not continue. Please try again.") from exc
