from datetime import datetime, timedelta
from backend.state import TripState, DaySchedule
from backend.utils.llm import call_llm, parse_json_response


ITINERARY_PROMPT = """Plan a complete {duration_days}-day trip to {destination}.

Trip dates: {start_date} to {end_date}
User interests: {interests}
Budget level: {budget_level}

Weather by day:
{weather_block}

Available attractions for this destination:
{attractions_block}

Data availability notes for this trip:
{availability_notes}

Rules:
- Distribute attractions across the days. Each attraction should be used
  on AT MOST ONE day -- do not repeat the same named attraction on
  multiple days.
- Prefer attractions from the list above. Do not invent named landmarks
  or businesses that aren't in the list.
- If there are more days than attractions, fill remaining days with
  generic, safe-to-suggest local experiences instead (e.g. "explore a
  local market", "relax at a nearby cafe", "a leisure walk through the
  neighborhood") rather than reusing an attraction from an earlier day.
- For each day, check that day's weather: high precipitation chance ->
  prefer indoor activities; clear -> outdoor is fine. If a day's weather
  says "no forecast available" or is a seasonal average, just use a
  balanced mix without weather-specific reasoning for that day.
- If budget is "budget", prioritize free/low-cost activities. If "luxury",
  premium experiences are welcome. If "mid", no special treatment needed.
- Pick 2-4 things per day, spread across morning/afternoon/evening.

Return JSON exactly in this shape -- one entry per day, in order:
{{
  "days": [
    {{
      "day": 1,
      "date": "YYYY-MM-DD",
      "morning": "string",
      "afternoon": "string",
      "evening": "string",
      "notes": "string, any short caveat or tip for this day",
      "attractions_used": ["exact names from the attractions list used this day"]
    }}
  ]
}}
No text outside the JSON object.
"""


def _date_range(start_date: str, end_date: str) -> list[str]:
    start = datetime.strptime(start_date, "%Y-%m-%d").date()
    end = datetime.strptime(end_date, "%Y-%m-%d").date()
    days, current = [], start
    while current <= end:
        days.append(current.isoformat())
        current += timedelta(days=1)
    return days


def _build_weather_block(weather: list[dict], all_dates: list[str]) -> str:
    by_date = {w["date"]: w for w in weather}
    lines = []
    for d in all_dates:
        w = by_date.get(d)
        if w:
            label = "forecast" if w.get("is_forecast") else "seasonal average (not day-specific)"
            lines.append(f"  {d}: {w['condition']}, {w['temp_low']}-{w['temp_high']}°C, {w['precipitation_chance']}% precipitation ({label})")
        else:
            lines.append(f"  {d}: no forecast available")
    return "\n".join(lines)


def _check_for_repeats(day_schedules: list[DaySchedule]) -> list[str]:
    seen = {}
    repeats = []
    for d in day_schedules:
        for name in d["attractions_used"]:
            if name in seen:
                repeats.append(f'"{name}" used on both Day {seen[name]} and Day {d["day"]}')
            else:
                seen[name] = d["day"]
    return repeats


def plan_itinerary_node(state: TripState) -> dict:
    all_dates = _date_range(state["start_date"], state["end_date"])
    attractions = (state["attractions"].get("data") or {}).get("places", [])

    prompt = ITINERARY_PROMPT.format(
        duration_days=state["duration_days"],
        destination=state["destination"],
        start_date=state["start_date"],
        end_date=state["end_date"],
        interests=", ".join(state["interests"]) if state["interests"] else "no specific interests given, general sightseeing",
        budget_level=state["budget_level"],
        weather_block=_build_weather_block(state["weather"], all_dates),
        attractions_block=attractions if attractions else "(none available -- use generic local experiences for every day per the rules above)",
        availability_notes=state["availability_notes"],
    )

    raw = call_llm(prompt, provider="gemini", json_mode=True, temperature=0.5)
    parsed = parse_json_response(raw)

    day_schedules = [
        DaySchedule(
            day=d.get("day"), date=d.get("date"),
            morning=d.get("morning", ""), afternoon=d.get("afternoon", ""),
            evening=d.get("evening", ""), notes=d.get("notes", ""),
            attractions_used=d.get("attractions_used", []),
        )
        for d in parsed.get("days", [])
    ]

    repeats = _check_for_repeats(day_schedules)
    extra_note = ""
    if repeats:
        extra_note = "\n[internal check] Possible repeated attractions: " + "; ".join(repeats)

    return {
        "day_schedules": day_schedules,
        "availability_notes": state["availability_notes"] + extra_note,
    }
