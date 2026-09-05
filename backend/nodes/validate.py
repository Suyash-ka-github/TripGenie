from datetime import date
from langgraph.types import interrupt
from backend.state import TripState
from backend.utils.llm import call_llm, parse_json_response


FOLLOWUP_DATE_PARSE_PROMPT = """The user was asked to clarify their trip dates or duration.
Today's date is {today}. Their reply was:

\"\"\"{answer}\"\"\"

Return JSON: {{"start_date": string or null, "end_date": string or null, "duration_days": integer or null}}
No text outside the JSON object.
"""


def _merge_date_answer(state: TripState, answer: str) -> TripState:
    prompt = FOLLOWUP_DATE_PARSE_PROMPT.format(today=date.today().isoformat(), answer=answer)
    raw = call_llm(prompt, provider="groq", json_mode=True, temperature=0.1)
    parsed = parse_json_response(raw)
    if parsed.get("start_date"):
        state["start_date"] = parsed["start_date"]
    if parsed.get("end_date"):
        state["end_date"] = parsed["end_date"]
    if parsed.get("duration_days"):
        state["duration_days"] = parsed["duration_days"]
    return state


def check_destination_node(state: TripState) -> TripState:
    if not state.get("destination"):
        answer = interrupt({"question": "Which country or city are you planning to visit?"})
        state["destination"] = answer
    return state


def check_dates_node(state: TripState) -> TripState:
    if not state.get("start_date") and not state.get("duration_days"):
        answer = interrupt({"question": "How many days are you planning, or do you have specific dates in mind?"})
        state = _merge_date_answer(state, answer)
    return state


def check_date_range_node(state: TripState) -> TripState:
    if state.get("duration_days") and not state.get("start_date"):
        answer = interrupt({"question": "Could you specify from which to which date?"})
        state = _merge_date_answer(state, answer)
    return state
