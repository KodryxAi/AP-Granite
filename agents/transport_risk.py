#!/usr/bin/env python3
"""TRANSPORT RISK AGENT — Route delays, weather impact, alternative routing."""

from agents.base_agent import BaseAgent
from datetime import datetime


class TransportRiskAgent(BaseAgent):

    def __init__(self, data_dir, memory_dir):
        super().__init__("transport_risk", data_dir, memory_dir)

    def get_priority(self, context):
        return 70

    def run(self, context, retry=False):
        result = {"agent": "transport_risk", "status": "ok", "routes": []}

        try:
            transport_data = self._load_csv("transport_events.csv")
            weather_data = self._load_csv("weather_data.csv")

            today = datetime.now().strftime("%Y-%m-%d")

            # Today's weather
            today_weather = {}
            if weather_data:
                for row in weather_data:
                    if row.get("date") == today:
                        today_weather = row
                        break

            routes_summary = {}
            for row in transport_data:
                if row.get("date") != today:
                    continue
                key = f"{row.get('origin','?')} -> {row.get('destination','?')}"
                if key not in routes_summary:
                    routes_summary[key] = {
                        "origin": row.get("origin", ""),
                        "destination": row.get("destination", ""),
                        "route": row.get("route", ""),
                        "base_hours": float(row.get("base_hours", 4)),
                        "delays": [],
                        "total_trips": 0,
                    }
                routes_summary[key]["total_trips"] += 1
                if row.get("delayed") == "1":
                    routes_summary[key]["delays"].append(float(row.get("delay_hours", 0)))

            # Weather impact
            routes = []
            for key, info in routes_summary.items():
                status = "CLEAR"
                risk = "low"
                delay_msg = ""
                n_delays = len(info["delays"])
                total = info["total_trips"]
                delay_rate = n_delays / total if total > 0 else 0

                if delay_rate > 0.3:
                    risk = "high"
                    status = "DELAYED"
                    avg_delay = sum(info["delays"]) / n_delays if n_delays > 0 else 0
                    delay_msg = f"Avg delay: {avg_delay:.1f}h ({n_delays}/{total} trips)"
                elif delay_rate > 0.1:
                    risk = "medium"
                    status = "CAUTION"
                    avg_delay = sum(info["delays"]) / n_delays if n_delays > 0 else 0
                    delay_msg = f"Some delays: avg {avg_delay:.1f}h"

                if today_weather and today_weather.get("weather_condition") in ("rainy", "stormy"):
                    if risk == "low":
                        risk = "medium"
                        status = "WEATHER CAUTION"
                        delay_msg = "Light rain expected"
                    else:
                        risk = "high"
                        status = "WEATHER DELAY"
                        delay_msg = "Heavy rain may cause delays"

                routes.append({
                    "origin": info["origin"],
                    "destination": info["destination"],
                    "route": info["route"],
                    "base_hours": info["base_hours"],
                    "status": status,
                    "risk": risk,
                    "delay_info": delay_msg,
                })

            result["routes"] = routes
            result["weather_today"] = f"{today_weather.get('weather_condition','unknown')}, {today_weather.get('temp_c','?')}C" if today_weather else "No weather data"
            result["confidence"] = 0.8 if transport_data else 0.5
            self._log_run(result)

        except Exception as e:
            result["status"] = "failed"
            result["error"] = str(e)

        return result
