#!/usr/bin/env python3
"""
FORECAST ACCURACY AGENT
Compares agent predictions against actual demand from Forecast_Target sheet.
Feeds back into the orchestrator's meta-learning loop.
"""

import os, json
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict

from agents.base_agent import BaseAgent


class ForecastAccuracyAgent(BaseAgent):
    """
    PRC: Load forecast_targets.csv + demand_history.csv
    RSN: Compare predictions vs actuals, calculate error metrics
    PLN: Identify which distributors/models need recalibration
    EXE: Generate accuracy report with MAE, MAPE, bias
    RFL: Flag models with >15% MAPE for retraining
    ADP: Adjust forecast confidence weights based on accuracy
    MET: Store accuracy history for continuous improvement
    """

    def __init__(self, data_dir, memory_dir):
        super().__init__("forecast_accuracy", data_dir, memory_dir)
        self.threshold_warning = 0.15  # 15% MAPE triggers warning
        self.threshold_critical = 0.25  # 25% MAPE triggers retrain

    def get_priority(self, context):
        return 85  # High priority - accuracy feedback is critical

    def run(self, context, retry=False):
        result = {
            "agent": "forecast_accuracy",
            "status": "ok",
            "confidence": 0.85,
        }

        try:
            targets = self._load_csv("forecast_targets.csv")
            demand = self._load_csv("demand_history.csv")

            if not targets or not demand:
                return {"status": "failed", "error": "No accuracy data available", "accuracy": {}, "overall_mape": None}

            # PERCEIVE: Build actual vs forecast comparison
            # Build daily actual demand lookup
            actual_by_date = {}
            for row in demand:
                d = row.get("date", "")
                actual_by_date[d] = float(row.get("demand_birds", 0))

            # REASON: Calculate per-distributor accuracy
            distributor_errors = defaultdict(list)
            all_errors = []

            for row in targets:
                date = row.get("date", "")
                actual = float(row.get("actual_demand", 0))
                forecast = float(row.get("forecast_30_day", 0))

                if actual <= 0 or forecast <= 0:
                    continue

                error_pct = abs(actual - forecast) / actual
                bias = (actual - forecast) / actual  # Positive = under-forecast

                dist_code = row.get("distributor_code", "all")
                dist_name = row.get("distributor_name", dist_code)

                entry = {
                    "date": date,
                    "distributor": dist_code,
                    "distributor_name": dist_name,
                    "actual": int(actual),
                    "forecast": int(forecast),
                    "error_pct": round(error_pct, 3),
                    "bias": round(bias, 3),
                    "accurate": error_pct < self.threshold_warning,
                }
                distributor_errors[dist_name].append(entry)
                all_errors.append(entry)

            # PLAN: Calculate aggregate metrics
            if not all_errors:
                return {"status": "failed", "error": "No valid comparison data"}

            overall_mape = round(sum(e["error_pct"] for e in all_errors) / len(all_errors), 3)
            overall_bias = round(sum(e["bias"] for e in all_errors) / len(all_errors), 3)
            accurate_count = sum(1 for e in all_errors if e["accurate"])
            total_count = len(all_errors)
            accuracy_rate = round(accurate_count / total_count, 3) if total_count > 0 else 0

            # Per-distributor metrics
            dist_accuracy = {}
            for dist_name, entries in distributor_errors.items():
                mape = round(sum(e["error_pct"] for e in entries) / len(entries), 3)
                bias = round(sum(e["bias"] for e in entries) / len(entries), 3)
                acc = round(sum(1 for e in entries if e["accurate"]) / len(entries), 3)
                dist_accuracy[dist_name] = {
                    "mape": mape,
                    "bias": bias,
                    "accuracy_rate": acc,
                    "samples": len(entries),
                    "status": "good" if mape < self.threshold_warning else ("warning" if mape < self.threshold_critical else "critical"),
                }

            # EXECUTE: Generate accuracy report
            # Monthly trend
            monthly_errors = defaultdict(list)
            for e in all_errors:
                month = e["date"][:7]
                monthly_errors[month].append(e["error_pct"])
            monthly_mape = {m: round(sum(v)/len(v), 3) for m, v in sorted(monthly_errors.items())}

            # REFLECT: Identify problem areas
            issues = []
            for dist_name, metrics in dist_accuracy.items():
                if metrics["status"] == "critical":
                    issues.append(f"{dist_name}: MAPE {metrics['mape']:.1%} — needs retraining")
                elif metrics["status"] == "warning":
                    issues.append(f"{dist_name}: MAPE {metrics['mape']:.1%} — monitor closely")

            needs_retrain = any(m["status"] == "critical" for m in dist_accuracy.values())

            result["accuracy"] = {
                "overall_mape": overall_mape,
                "overall_bias": overall_bias,
                "accuracy_rate": accuracy_rate,
                "total_comparisons": total_count,
                "distributor_metrics": dist_accuracy,
                "monthly_mape": dict(list(monthly_mape.items())[-12:]),  # Last 12 months
                "recent_errors": sorted(all_errors, key=lambda x: x["error_pct"], reverse=True)[:10],
            }
            result["issues"] = issues
            result["needs_retrain"] = needs_retrain
            result["confidence"] = min(0.95, 0.5 + total_count / 500)
            result["status"] = "good" if overall_mape < self.threshold_warning else ("warning" if overall_mape < self.threshold_critical else "critical")

            # ADP: Store in agent memory for meta-learning
            self._local_memory["last_accuracy"] = {
                "overall_mape": overall_mape,
                "overall_bias": overall_bias,
                "accuracy_rate": accuracy_rate,
                "timestamp": datetime.now().isoformat(),
            }
            self._save_memory()
            self._log_run(result)

        except Exception as e:
            result["status"] = "failed"
            result["error"] = str(e)

        return result
