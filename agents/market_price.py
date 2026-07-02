#!/usr/bin/env python3
"""MARKET PRICE AGENT — Feed ingredient price trends and predictions."""

from agents.base_agent import BaseAgent
from datetime import datetime


class MarketPriceAgent(BaseAgent):

    def __init__(self, data_dir, memory_dir):
        super().__init__("market_price", data_dir, memory_dir)

    def get_priority(self, context):
        return 65

    def run(self, context, retry=False):
        result = {"agent": "market_price", "status": "ok", "prices": {}}

        try:
            feed_data = self._load_csv("feed_prices.csv")

            if not feed_data:
                return {"prices": {"corn": "N/A", "soy": "N/A"}, "status": "failed"}

            recent = feed_data[-30:]
            latest = feed_data[-1] if feed_data else {}

            prices = {
                "corn": f"Rs {latest.get('corn_price_kg','N/A')}/kg",
                "soy": f"Rs {latest.get('soy_price_kg','N/A')}/kg",
                "finished_feed": f"Rs {latest.get('finished_feed_price_kg','N/A')}/kg",
                "supplier": latest.get("supplier", "N/A"),
            }

            # 30-day trend
            monthly_prices = [float(r.get("finished_feed_price_kg", 0)) for r in recent if r.get("finished_feed_price_kg")]
            trend = "stable"
            if monthly_prices and len(monthly_prices) > 1:
                first, last = monthly_prices[0], monthly_prices[-1]
                if last > first * 1.05:
                    trend = "rising"
                elif last < first * 0.95:
                    trend = "falling"

            result["prices"] = prices
            result["trend"] = trend
            result["30day_avg_feed_price"] = round(sum(monthly_prices) / len(monthly_prices), 1) if monthly_prices else "N/A"
            result["confidence"] = 0.85

            self._log_run(result)

        except Exception as e:
            result["status"] = "failed"
            result["error"] = str(e)

        return result


class InventoryAgent(BaseAgent):

    def __init__(self, data_dir, memory_dir):
        super().__init__("inventory", data_dir, memory_dir)

    def get_priority(self, context):
        return 60

    def run(self, context, retry=False):
        result = {"agent": "inventory", "status": "ok"}

        try:
            inv_data = self._load_csv("inventory_data.csv")

            if not inv_data:
                return {"status": "No inventory data"}

            latest = inv_data[-1]
            stock = float(latest.get("feed_stock_kg", 0))
            daily_usage = float(latest.get("daily_usage_kg", 240))
            stockout_risk = latest.get("stockout_risk", "0")
            days_left = float(latest.get("days_until_empty", 999))
            reorder = latest.get("reorder_triggered", "0")

            result["status"] = f"Stock: {int(stock)} kg | Using {int(daily_usage)} kg/day | ~{days_left:.1f} days remaining"
            result["feed_stock_kg"] = int(stock)
            result["daily_usage_kg"] = int(daily_usage)
            result["days_until_empty"] = days_left
            result["stockout_risk"] = stockout_risk
            result["reorder_triggered"] = reorder
            result["confidence"] = 0.9 if inv_data else 0.5

            self._log_run(result)

        except Exception as e:
            result["status"] = "failed"
            result["error"] = str(e)

        return result
