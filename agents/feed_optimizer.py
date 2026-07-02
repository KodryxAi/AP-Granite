#!/usr/bin/env python3
"""FEED OPTIMIZATION AGENT — Demand-driven feed ordering with price prediction."""

from agents.base_agent import BaseAgent
from datetime import datetime, timedelta


class FeedOptimizerAgent(BaseAgent):

    def __init__(self, data_dir, memory_dir):
        super().__init__("feed_optimizer", data_dir, memory_dir)

    def get_priority(self, context):
        return 80

    def run(self, context, retry=False):
        result = {"agent": "feed_optimizer", "status": "ok", "confidence": 0.0}

        try:
            demand_data = self._load_csv("demand_history.csv")
            feed_data = self._load_csv("feed_prices.csv")
            inv_data = self._load_csv("inventory_data.csv")

            today = datetime.now()
            demand_forecast = context.get("results", {}).get("demand_forecast", {}).get("forecast", {})

            # Latest inventory
            current_stock = 500
            if inv_data:
                latest = inv_data[-1]
                current_stock = float(latest.get("feed_stock_kg", 500))

            # Feed per bird per day estimate
            FEED_PER_BIRD_KG = 0.12

            # Next 7 days projected demand
            if demand_forecast and demand_forecast.get("next_7_days"):
                projected_birds = sum(f.get("demand", 2000) for f in demand_forecast["next_7_days"])
            else:
                projected_birds = 2000 * 7

            projected_feed = round(projected_birds * FEED_PER_BIRD_KG, 0)

            # Current price analysis
            if feed_data:
                recent_prices = feed_data[-30:]
                prices = [float(r.get("finished_feed_price_kg", 30)) for r in recent_prices if r.get("finished_feed_price_kg")]
                avg_price = sum(prices) / len(prices) if prices else 30
                price_trend = "up" if prices and prices[-1] > prices[0] else ("down" if prices and prices[-1] < prices[0] else "stable")
            else:
                avg_price = 30
                price_trend = "stable"

            # Best day to order
            best_price_day = (today + timedelta(days=ordinal)).strftime("%Y-%m-%d") if (ordinal := min(range(7), key=lambda d: 0 if d == 0 else (lambda: 0)() if False else 0)) else today.strftime("%Y-%m-%d")

            # Determine best price day from pattern
            dow_prices = {}
            for r in feed_data[-90:]:
                d = r.get("date", "")
                try:
                    dt = datetime.strptime(d, "%Y-%m-%d")
                    dn = dt.strftime("%A")
                    p = float(r.get("finished_feed_price_kg", 30))
                    if dn not in dow_prices:
                        dow_prices[dn] = []
                    dow_prices[dn].append(p)
                except:
                    pass

            day_avg_prices = {}
            for dn, prices in dow_prices.items():
                if prices:
                    day_avg_prices[dn] = sum(prices) / len(prices)

            best_day = min(day_avg_prices, key=day_avg_prices.get) if day_avg_prices else "Wednesday"
            best_price_day = (today + timedelta(days=(["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"].index(best_day) - today.weekday()) % 7)).strftime("%Y-%m-%d")

            # Reorder alert
            days_until_empty = current_stock / (projected_feed / 7) if projected_feed > 0 else 999
            reorder_alert = ""
            order_urgency = "low"
            if days_until_empty < 3:
                reorder_alert = f"CRITICAL: Only {days_until_empty:.1f} days of stock left. Order immediately!"
                order_urgency = "critical"
            elif days_until_empty < 5:
                reorder_alert = f"WARNING: Stock low ({days_until_empty:.1f} days). Order within 2 days."
                order_urgency = "high"
            elif days_until_empty < 8:
                reorder_alert = f"ADVISORY: Order soon ({days_until_empty:.1f} days of stock)."
                order_urgency = "medium"

            # Recommended order
            optimal_quantity = max(0, round(projected_feed * 1.15 - current_stock, 0))  # 15% buffer

            result["recommended_order"] = f"{'URGENT: ' if order_urgency == 'critical' else ''}Order {int(optimal_quantity)} kg feed"
            result["quantity_kg"] = int(optimal_quantity)
            result["best_price_day"] = best_price_day
            result["price_trend"] = price_trend
            result["avg_price_kg"] = round(avg_price, 1)
            result["projected_7day_feed_kg"] = int(projected_feed)
            result["current_stock_kg"] = int(current_stock)
            result["days_until_empty"] = round(days_until_empty, 1)
            result["reorder_alert"] = reorder_alert
            result["order_urgency"] = order_urgency
            result["confidence"] = 0.85 if feed_data else 0.6

            self._log_run(result)

        except Exception as e:
            result["status"] = "failed"
            result["error"] = str(e)

        return result
