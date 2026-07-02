#!/usr/bin/env python3
"""
DEMAND FORECAST AGENT — v2
Upgraded with seasonal decomposition + moving window + accuracy self-correction.
Reads forecast_targets.csv to learn from past errors and adjust predictions.
Supports per-distributor queries by name.
"""

import os, json, math, random
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict, deque

from agents.base_agent import BaseAgent


class DemandForecastAgent(BaseAgent):
    """
    PRC: Load demand_history.csv + forecast_targets.csv + distributor_demand.csv
    RSN: Seasonal decomposition, trend analysis, accuracy bias correction
    PLN: 7-day window or custom period based on query
    EXE: Generate forecast with confidence intervals using moving window
    RFL: Compare vs recent actuals, adjust bias
    ADP: Update seasonal factors based on accuracy drift
    MET: Store error patterns for next run
    """

    def __init__(self, data_dir, memory_dir):
        super().__init__("demand_forecast", data_dir, memory_dir)
        self.seasonal_factors = self._load_memory().get("seasonal_factors", {})
        self.bias_correction = self._load_memory().get("bias_correction", 0)

    def get_priority(self, context):
        return 90

    def run(self, context, retry=False):
        result = {"agent": "demand_forecast", "status": "ok", "confidence": 0.0, "forecast": {}}

        try:
            # Load data sources
            demand_data = self._load_csv("demand_history.csv")
            targets = self._load_csv("forecast_targets.csv")
            dist_data = self._load_csv("distributor_demand.csv")

            if not demand_data:
                return {"status": "failed", "error": "No demand data"}

            query = context.get("query", "").lower()
            is_retry = context.get("_retry_mode", False) or retry

            # ── PERCEIVE: Extract distributor and date context ──
            distributor_name = None
            known_distributors = [
                "rs poultry feeds", "sri krishna poultry farm", "siddhi vinayaka traders",
                "aswini farms", "mbs farms", "balaji poultry farms", "sashi poultry farm",
                "sri venkateswara poultry farm", "monika poultry farms", "srinivasa poultry farm",
            ]
            for dist in known_distributors:
                if dist in query:
                    distributor_name = dist
                    break

            # ── REASON: Load the right data slice ──
            if distributor_name and dist_data:
                # Per-distributor forecast
                dist_rows = [r for r in dist_data if r.get("distributor_name", "").lower() == distributor_name]
                if dist_rows:
                    demand_rows = dist_rows
                else:
                    demand_rows = demand_data
            else:
                demand_rows = demand_data

            today = datetime.now()
            recent = [d for d in demand_rows if self._parse_date(d.get("date", ""))]
            recent = recent[-180:]  # Last 180 days

            if not recent:
                return {"status": "failed", "error": "No recent data"}

            # ── REASON: Seasonal decomposition ──
            # Group by day-of-week
            dow_demand = defaultdict(list)
            month_demand = defaultdict(list)

            # Determine demand column
            demand_col = "feed_demand_kg" if "feed_demand_kg" in recent[0] else "demand_birds"

            for row in recent:
                try:
                    dt = datetime.strptime(row["date"], "%Y-%m-%d")
                except:
                    continue
                demand = float(row.get(demand_col, 0))
                if demand <= 0:
                    continue
                dow_demand[dt.strftime("%A")].append(demand)
                month_demand[dt.month].append(demand)

            # Baseline: last 30 days moving average
            recent_30 = [float(r.get(demand_col, 0)) for r in recent[-30:] if float(r.get(demand_col, 0)) > 0]
            baseline = sum(recent_30) / len(recent_30) if recent_30 else 120000

            # DOW factors (ratio vs baseline)
            dow_factor = {}
            for dow, vals in dow_demand.items():
                if vals:
                    avg = sum(vals) / len(vals)
                    dow_factor[dow] = avg / baseline if baseline > 0 else 1.0

            # Month factors
            month_factor = {}
            for m, vals in month_demand.items():
                if vals:
                    avg = sum(vals) / len(vals)
                    month_factor[m] = avg / baseline if baseline > 0 else 1.0

            # ── Trend: linear regression on last 30 days ──
            if len(recent_30) > 5:
                x_vals = list(range(len(recent_30)))
                n = len(x_vals)
                x_mean = sum(x_vals) / n
                y_mean = sum(recent_30) / n
                num = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_vals, recent_30))
                den = sum((x - x_mean) ** 2 for x in x_vals)
                slope = num / den if den > 0 else 0
                trend_per_day = slope / y_mean if y_mean > 0 else 0
            else:
                trend_per_day = 0

            trend_label = "up" if trend_per_day > 0.003 else ("down" if trend_per_day < -0.003 else "stable")

            # ── Bias correction from accuracy data ──
            if targets:
                recent_targets = [t for t in targets[-200:]
                                  if float(t.get("actual_demand", 0)) > 0 and float(t.get("forecast_30_day", 0)) > 0]
                if recent_targets:
                    errors = [(float(t["actual_demand"]) - float(t["forecast_30_day"])) / float(t["actual_demand"])
                              for t in recent_targets if float(t["actual_demand"]) > 0]
                    if errors:
                        self.bias_correction = sum(errors) / len(errors)

            # ── EXECUTE: Generate 7-day forecast ──
            day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
            forecast = []
            peak_days = []

            for i in range(7):
                d = today + timedelta(days=i)
                dow_name = d.strftime("%A")
                month = d.month

                # Base from moving average
                base = baseline

                # DOW adjustment
                df = dow_factor.get(dow_name, 1.0)
                base *= df

                # Month adjustment
                mf = month_factor.get(month, 1.0)
                base *= mf

                # Trend adjustment (daily compounding)
                base *= (1 + trend_per_day) ** i

                # Bias correction from past accuracy
                base *= (1 - self.bias_correction * 0.5)

                # Weekend / holiday bump
                if d.weekday() >= 5:
                    base *= 1.08

                # Seasonality
                if month in (10, 11, 12):
                    base *= 1.05  # Festival season
                elif month in (3, 4, 5):
                    base *= 0.95  # Summer dip

                noise = random.uniform(-0.03, 0.03)
                demand_forecast = round(base * (1 + noise))
                conf_interval = 0.08 + abs(self.bias_correction) * 0.3

                forecast.append({
                    "date": d.strftime("%Y-%m-%d"),
                    "day": dow_name,
                    "demand": demand_forecast,
                    "lower_bound": round(demand_forecast * (1 - conf_interval)),
                    "upper_bound": round(demand_forecast * (1 + conf_interval)),
                    "is_weekend": 1 if d.weekday() >= 5 else 0,
                })

                if demand_forecast > baseline * 1.10:
                    peak_days.append(d.strftime("%Y-%m-%d"))

            if is_retry:
                for f in forecast:
                    f["lower_bound"] = round(f["demand"] * 0.82)
                    f["upper_bound"] = round(f["demand"] * 1.18)
                    f["retry_adjusted"] = True

            # Confidence based on data quality + accuracy
            n_samples = len(recent_30)
            accuracy_factor = max(0.5, 1.0 - abs(self.bias_correction))
            confidence = min(0.95, (n_samples / 90 * 0.7 + 0.2) * accuracy_factor)

            tips = []
            if peak_days:
                tips.append(f"Peak demand on {', '.join(peak_days[:3])}")
            if trend_label == "up":
                tips.append("Upward trend detected — increase buffer stock 10%")
            if abs(self.bias_correction) > 0.05:
                direction = "under" if self.bias_correction > 0 else "over"
                tips.append(f"Model tends to {direction}-forecast by {abs(self.bias_correction)*100:.1f}% — adjusted")

            source = distributor_name.title() if distributor_name else "All Distributors (Aggregated)"

            result["forecast"] = {
                "next_7_days": forecast,
                "trend": trend_label,
                "avg_demand": round(baseline),
                "peak_days": peak_days,
                "bias_correction": round(self.bias_correction, 3),
                "source": source,
                "distributor": distributor_name or "all",
                "confidence_interval": round(conf_interval * 100),
            }
            result["confidence"] = confidence
            result["tips"] = tips
            result["seasonal_factors"] = {
                "dow": {k: round(v, 3) for k, v in dow_factor.items()},
                "month": {str(k): round(v, 3) for k, v in month_factor.items()},
                "trend_per_day": round(trend_per_day, 5),
            }

            # ── META-LEARN: Store seasonal factors ──
            self._local_memory["seasonal_factors"] = {
                "dow": {k: round(v, 3) for k, v in dow_factor.items()},
                "month": {str(k): round(v, 3) for k, v in month_factor.items()},
                "trend_per_day": round(trend_per_day, 5),
                "bias_correction": round(self.bias_correction, 3),
            }
            self._local_memory["last_run"] = datetime.now().isoformat()
            self._save_memory()
            self._log_run(result)

        except Exception as e:
            result["status"] = "failed"
            result["error"] = str(e)

        return result

    def _parse_date(self, date_str):
        try:
            return datetime.strptime(str(date_str), "%Y-%m-%d")
        except:
            return None
