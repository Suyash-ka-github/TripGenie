from dotenv import load_dotenv
load_dotenv()

from langgraph.types import Command

from graph import graph
from state import new_trip_state
config = {"configurable": {"thread_id": "demo-1"}}

user_prompt = input("What trip do you want to plan?\n> ")
state = new_trip_state(user_prompt)
result = graph.invoke(state, config=config)

while result.get("__interrupt__"):
    question = result["__interrupt__"][0].value["question"]
    answer = input(f"\n{question}\n> ")
    result = graph.invoke(Command(resume=answer), config=config)

fi = result["final_itinerary"]
print("\n" + "=" * 60)
print(f"YOUR TRIP TO {fi['destination'].upper()}")
print("=" * 60)
print(f"Dates: {fi['dates']} ({fi['duration_days']} days)\n")
print(f"✈️  Flights: {fi['flight_summary']}")
print(f"🏨 Hotel: {fi['hotel_summary']}\n")

for d in fi["day_schedules"]:
    print(f"Day {d['day']} ({d['date']}):")
    print(f"  Morning: {d['morning']}")
    print(f"  Afternoon: {d['afternoon']}")
    print(f"  Evening: {d['evening']}")
    if d["notes"]:
        print(f"  Note: {d['notes']}")
    print()

print(fi["closing_notes"])
