"""
Trip Planning System with Human-in-the-Loop

This script demonstrates a simple HITL system for planning a trip with three steps:
1. Destination selection with LLM suggestion
2. Flight selection with LLM suggestion
3. Itinerary generation with LLM suggestion

Each step includes human verification and modification options.
"""

import json
from typing import Dict, Optional, List
from dataclasses import dataclass
from openai import OpenAI
import os
from pydantic import BaseModel, Field

@dataclass
class TripPlan:
    """Represents a complete trip plan."""
    destination: str
    departure_city: str
    flight_info: Dict
    itinerary: Dict

class FlightInfo(BaseModel):
    """Model for flight information."""
    flight_number: str = Field(description="Flight number")
    departure_time: str = Field(description="Departure time in HH:MM format")
    arrival_time: str = Field(description="Arrival time in HH:MM format")
    airline: str = Field(description="Name of the airline")

class Itinerary(BaseModel):
    """Model for daily itinerary."""
    daily_activities: List[List[str]] = Field(description="List of activities for each day of the trip")

class TripPlanner:
    def __init__(self):
        self.client = OpenAI(
            api_key=os.environ["DEEPSEEK_API_KEY"],
            base_url="https://api.deepseek.com",
        )
        self.trip_plan = None

    def suggest_destination(self) -> str:
        """Use LLM to suggest a travel destination."""
        prompt = """Suggest an interesting travel destination. 
        Consider factors like weather, tourist attractions, and cultural experiences.
        Return only the destination name, nothing else."""

        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": "You are a helpful travel assistant."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"Error getting destination suggestion: {e}")
            return "Paris"  # Fallback destination

    def suggest_flight(self, departure_city: str, destination: str) -> FlightInfo:
        """Use LLM to suggest a fictional flight."""
        schema = json.dumps(FlightInfo.model_json_schema(), indent=2)
        prompt = f"""Generate a fictional flight from {departure_city} to {destination}.
        Include departure time, arrival time, airline, and flight number."""

        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": f"You are a helpful travel assistant. Return a JSON object matching this schema:\n{schema}"},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.7
            )
            return FlightInfo.model_validate_json(response.choices[0].message.content)
        except Exception as e:
            print(f"Error getting flight suggestion: {e}")
            return FlightInfo(
                flight_number="AA123",
                departure_time="10:00",
                arrival_time="12:00",
                airline="Example Airlines"
            )

    def generate_itinerary(self, destination: str) -> Itinerary:
        """Use LLM to generate a brief itinerary."""
        schema = json.dumps(Itinerary.model_json_schema(), indent=2)
        prompt = f"""Generate a brief 3-day itinerary for {destination}.
        Include 2-3 activities per day."""

        try:
            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": f"You are a helpful travel assistant. Return a JSON object matching this schema:\n{schema}"},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.7
            )
            return Itinerary.model_validate_json(response.choices[0].message.content)
        except Exception as e:
            print(f"Error generating itinerary: {e}")
            return Itinerary(
                daily_activities=[
                    ["Morning activity", "Afternoon activity"],
                    ["Morning activity", "Afternoon activity"],
                    ["Morning activity", "Afternoon activity"],
                ]
            )

    def get_human_confirmation(self, prompt: str) -> bool:
        """Get human confirmation for a suggestion."""
        while True:
            choice = input(f"{prompt} (y/n): ").lower().strip()
            if choice in ['y', 'n']:
                return choice == 'y'
            print("Please enter 'y' or 'n'")

    def get_non_empty_input(self, prompt: str) -> str:
        """Prompt until the user enters a non-empty value."""
        while True:
            value = input(prompt).strip()
            if value:
                return value
            print("Input cannot be empty. Please try again.")

    def plan_trip(self) -> None:
        """Run the complete trip planning process."""
        print("\n=== Welcome to the Trip Planner! ===\n")

        # Step 1: Destination Selection (HITL checkpoint)
        suggested_destination = self.suggest_destination()
        print(f"\nSuggested destination: {suggested_destination}")
        
        if self.get_human_confirmation("Would you like to use this destination?"):
            destination = suggested_destination
        else:
            destination = self.get_non_empty_input("Enter your preferred destination: ")
        
        # Step 2: Flight Selection (HITL checkpoint)
        departure_city = self.get_non_empty_input("\nEnter your departure city: ")
        suggested_flight = self.suggest_flight(departure_city, destination)
        
        print("\nSuggested flight:")
        print(f"Airline: {suggested_flight.airline}")
        print(f"Flight: {suggested_flight.flight_number}")
        print(f"Departure: {suggested_flight.departure_time}")
        print(f"Arrival: {suggested_flight.arrival_time}")

        if self.get_human_confirmation("Would you like to book this flight?"):
            flight_info = suggested_flight
        else:
            print("\nEnter your preferred flight details:")
            flight_info = FlightInfo(
                airline=self.get_non_empty_input("Airline: "),
                flight_number=self.get_non_empty_input("Flight number: "),
                departure_time=self.get_non_empty_input("Departure time (HH:MM): "),
                arrival_time=self.get_non_empty_input("Arrival time (HH:MM): "),
            )
        
        # Step 3: Itinerary Generation (HITL checkpoint)
        suggested_itinerary = self.generate_itinerary(destination)
        
        print("\nSuggested itinerary:")
        for index, activities in enumerate(suggested_itinerary.daily_activities, 1):
            print(f"\nDAY {index}:")
            for activity in activities:
                print(f"- {activity}")

        if self.get_human_confirmation("\nWould you like to use this itinerary?"):
            itinerary = suggested_itinerary
        else:
            print("\nEnter your custom 3-day itinerary (comma-separated activities per day):")
            custom_days = []
            for day in range(1, 4):
                raw = self.get_non_empty_input(f"Day {day} activities: ")
                custom_days.append([item.strip() for item in raw.split(",") if item.strip()])
            itinerary = Itinerary(daily_activities=custom_days)

        # Save the complete trip plan
        self.trip_plan = TripPlan(
            destination=destination,
            departure_city=departure_city,
            flight_info=flight_info,
            itinerary=itinerary
        )

        # Display final plan
        print("\n=== Your Trip Plan ===")
        print(f"Destination: {self.trip_plan.destination}")
        print(f"Departure from: {self.trip_plan.departure_city}")
        print("\nFlight Information:")
        print(f"Airline: {self.trip_plan.flight_info.airline}")
        print(f"Flight: {self.trip_plan.flight_info.flight_number}")
        print(f"Departure: {self.trip_plan.flight_info.departure_time}")
        print(f"Arrival: {self.trip_plan.flight_info.arrival_time}")
        print("\nItinerary:")
        for index, activities in enumerate(self.trip_plan.itinerary.daily_activities, 1):
            print(f"\nDAY {index}:")
            for activity in activities:
                print(f"- {activity}")

def main():
    planner = TripPlanner()
    planner.plan_trip()

if __name__ == "__main__":
    main() 