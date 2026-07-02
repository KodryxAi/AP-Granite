#!/usr/bin/env python3
"""DISEASE RISK AGENT — Predicts outbreak risk from weather + historical patterns."""

from agents.base_agent import BaseAgent
from datetime import datetime, timedelta
from collections import defaultdict


class DiseaseRiskAgent(BaseAgent):

    def __init__(self, data_dir, memory_dir):
        super().__init__("disease_risk", data_dir, memory_dir)

    def get_priority(self, context):
        return 75

    def run(self, context, retry=False):
        result = {"agent": "disease_risk", "status": "ok", "risk_level": "low"}

        try:
            disease_data = self._load_csv("disease_reports.csv")
            weather_data = self._load_csv("weather_data.csv")

            # Analyze recent outbreaks (last 30 days)
            today = datetime.now()
            recent_cases = defaultdict(int)
            active_diseases = defaultdict(list)
            total_recent = 0

            for row in disease_data:
                try:
                    d = datetime.strptime(row.get("date", ""), "%Y-%m-%d")
                except:
                    continue
                days_ago = (today - d).days
                if 0 <= days_ago <= 30:
                    disease = row.get("disease", "unknown")
                    cases = int(row.get("cases", 0))
                    region = row.get("region", "")
                    recent_cases[region] += cases
                    active_diseases[disease].append({"region": region, "cases": cases, "days_ago": days_ago})
                    total_recent += cases

            # Weather conditions that increase disease risk
            risk_score = 0
            risk_factors = []

            if weather_data:
                recent_weather = [r for r in weather_data[-14:] if r.get("date", "")]
                for w in recent_weather:
                    try:
                        # High humidity + rain = coccidia risk
                        if float(w.get("humidity_pct", 50)) > 65 and float(w.get("rainfall_mm", 0)) > 5:
                            risk_score += 2
                            risk_factors.append("High humidity + rainfall: Coccidiosis risk")
                        # High temps = heat stress + secondary infections
                        if float(w.get("temp_c", 30)) > 38:
                            risk_score += 1
                            risk_factors.append("Extreme heat: Heat stress + CRD risk")
                        # Temperature swings = Gumboro risk
                    except:
                        pass

            # Recent disease activity
            if total_recent > 500:
                risk_score += 5
                risk_factors.append(f"Active disease cluster: {total_recent} cases in 30 days")
            elif total_recent > 100:
                risk_score += 3
                risk_factors.append(f"Minor disease activity: {total_recent} cases")

            # Seasonal baseline
            month = today.month
            if 6 <= month <= 9:
                risk_score += 2  # Monsoon - high disease season
                risk_factors.append("Monsoon season: Elevated coccidia + CRD risk")
            elif 11 <= month <= 2:
                risk_score += 1  # Winter - respiratory
                risk_factors.append("Winter season: Respiratory disease risk")

            if risk_score >= 8:
                risk_level = "critical"
            elif risk_score >= 5:
                risk_level = "high"
            elif risk_score >= 3:
                risk_level = "moderate"
            else:
                risk_level = "low"

            # Most likely disease
            top_disease = max(active_diseases, key=lambda d: sum(c.get("cases", 0) for c in active_diseases[d])) if active_diseases else "None"

            # Recommendation from knowledge base
            recommendations = {
                "critical": "IMMEDIATE ACTION: Increase biosecurity. Restrict farm access. Start prophylactic antibiotics. Consult vet immediately.",
                "high": "WARNING: Increase biosecurity measures. Monitor birds twice daily. Vaccinate if behind schedule.",
                "moderate": "ADVISORY: Maintain normal biosecurity. Check vaccine schedules. Ensure clean litter.",
                "low": "Normal operations. Continue routine vaccination schedule.",
            }

            result["risk_level"] = risk_level
            result["risk_score"] = risk_score
            result["risk_factors"] = risk_factors[:3]
            result["active_regions"] = dict(sorted(recent_cases.items(), key=lambda x: x[1], reverse=True)[:3])
            result["disease"] = top_disease
            result["recommendation"] = recommendations.get(risk_level, "")
            result["confidence"] = min(0.9, 0.5 + total_recent / 1000 * 0.3)

            self._log_run(result)

        except Exception as e:
            result["status"] = "failed"
            result["error"] = str(e)

        return result
