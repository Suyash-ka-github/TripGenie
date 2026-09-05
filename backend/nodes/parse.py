from datetime import date
from backend.state import TripState
from backend.utils.llm import call_llm, parse_json_response


PARSE_PROMPT_TEMPLATE = """Extract trip-planning details from the user's message below.

Today's date is {today}. Use this to resolve any relative date expressions
("next month", "in 3 weeks", "this December").

User message:
\"\"\"{user_prompt}\"\"\"

Return a JSON object with exactly these fields:
{{
  "destination": string or null,
  "start_date": string or null,
  "end_date": string or null,
  "duration_days": integer or null,
  "interests": array of strings,
  "travelers": integer or null,
  "budget_level": string or null,      // one of "budget", "mid", "luxury" -- ONLY if a CATEGORY WORD was used (e.g. "cheap trip", "luxury getaway"). Do NOT set this just because a number was given.
  "budget_amount": integer or null,    // a SPECIFIC NUMBER the user gave for budget, e.g. "10000 rupees" -> 10000, "$500 budget" -> 500. null if no number was given.
  "origin_city": string or null,
  "currency": string or null
}}

Rules:
- If a field is not clearly stated or implied, output null. Do NOT guess.
- budget_level and budget_amount are usually mutually exclusive -- a message either uses a
  category word OR gives a number, rarely both. If a number is given, set budget_amount and
  leave budget_level null unless a category word was ALSO explicitly used.
- No text outside the JSON object.
"""


def parse_node(state: TripState) -> TripState:
    prompt = PARSE_PROMPT_TEMPLATE.format(today=date.today().isoformat(), user_prompt=state["user_prompt"])
    raw = call_llm(prompt, provider="groq", json_mode=True, temperature=0.1)
    parsed = parse_json_response(raw)

    state["destination"] = parsed.get("destination")
    state["start_date"] = parsed.get("start_date")
    state["end_date"] = parsed.get("end_date")
    state["duration_days"] = parsed.get("duration_days")
    state["interests"] = parsed.get("interests") or []
    state["travelers"] = parsed.get("travelers")
    state["origin_city"] = parsed.get("origin_city")
    state["budget_amount"] = parsed.get("budget_amount")

    if parsed.get("budget_level"):
        state["budget_level"] = parsed["budget_level"]
    if parsed.get("currency"):
        state["currency"] = parsed["currency"]
    return state
