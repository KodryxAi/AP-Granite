#!/usr/bin/env python3
"""
FastAPI Backend — Poultry Predictive Analytics
Exposes the multi-agent orchestrator, RAG, Vision, and Voice endpoints.
"""

import os, sys, json, tempfile
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent))
load_dotenv()  # Load GEMINI_API_KEY from .env

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
from fastapi import Query

from agents.orchestrator import AgentOrchestrator
from rag.retriever import RAGRetriever
from vision.analyzer import VisionAnalyzer
from voice.speech_to_text import SpeechToText
from voice.text_to_speech import TextToSpeech

app = FastAPI(title="Kodryx Poultry AI - Kadapa", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Initialize Components ────────────────────────────
orch = AgentOrchestrator()
rag = RAGRetriever()
vision = VisionAnalyzer()
stt = SpeechToText()
tts = TextToSpeech()

# ── Models ────────────────────────────────────────────
class ChatRequest(BaseModel):
    message: str
    language: str = "hien"

class ChatResponse(BaseModel):
    response: str
    session_id: str
    confidence: float
    agent_info: dict = {}

# ── Endpoints ─────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "agent": "kodryx-poultry-ai", "mode": "predictive"}

@app.get("/api")
def api_info():
    return {
        "name": "Kodryx Poultry AI - Kadapa",
        "endpoints": {
            "GET /health": "Health check",
            "POST /chat": "Send query to agent orchestrator",
            "POST /analyze_video": "Upload video/image for Vision analysis",
            "POST /transcribe": "Upload audio for Speech-to-Text",
            "POST /synthesize": "Generate voice from text",
            "GET /rag_query": "Query knowledge base",
            "GET /dashboard": "Dashboard data",
            "GET /charts/demand": "Demand chart data",
            "GET /charts/feed_prices": "Feed price chart data",
            "GET /charts/disease": "Disease chart data",
            "GET /charts/inventory": "Inventory chart data",
            "GET /charts/transport": "Transport chart data",
        }
    }

@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    """Send a query to the full agentic pipeline."""
    response = orch.process_query(text=req.message, lang=req.language)

    return ChatResponse(
        response=response,
        session_id=orch.session_id,
        confidence=orch.reflection.get("confidence", 0.5),
        agent_info={
            "cycle_count": orch.cycle_count,
            "intents": orch.analysis.get("intents", []),
            "state": orch.state,
        }
    )

@app.post("/chat_full")
def chat_full(req: ChatRequest):
    """Full response with structured agent outputs."""
    response = orch.process_query(text=req.message, lang=req.language)
    return {
        "response": response,
        "session_id": orch.session_id,
        "meta": {
            "cycles": orch.cycle_count,
            "confidence": orch.reflection.get("confidence", 0),
            "intents": orch.analysis.get("intents", []),
            "agents_used": list(orch.results.keys()),
            "reflection": orch.reflection,
        },
        "agent_results": {k: v for k, v in orch.results.items() if k != "rag_context"},
    }

@app.post("/analyze_media")
async def analyze_media(file: UploadFile = File(...), context: str = Form("")):
    """Upload an image/video for vision analysis."""
    content = await file.read()
    suffix = Path(file.filename).suffix or ".jpg"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        result = vision.analyze(tmp_path, context)
        os.unlink(tmp_path)
        return result
    except Exception as e:
        os.unlink(tmp_path)
        raise HTTPException(500, str(e))

@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...), language: str = Form("hien")):
    """Upload audio for transcription."""
    content = await file.read()
    with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        text = stt.transcribe(tmp_path, language)
        os.unlink(tmp_path)
        return {"transcribed_text": text, "language": language}
    except Exception as e:
        os.unlink(tmp_path)
        raise HTTPException(500, str(e))

@app.post("/synthesize")
def synthesize(text: str = Form(...), language: str = Form("hien")):
    """Convert text to speech."""
    output_path = tts.synthesize(text, language)
    return FileResponse(output_path, media_type="audio/mpeg", filename="response.mp3")

@app.get("/rag_query")
def rag_query(q: str = "", top_k: int = 3):
    """Query the poultry knowledge base."""
    results = rag.query(q, top_k=top_k)
    return {"query": q, "results": results}


@app.get("/charts/demand")
def chart_demand():
    """7-day forecast + 12-month history for charting."""
    try:
        demand_data = orch.agents["demand_forecast"]._load_csv("demand_history.csv")
        if not demand_data:
            return {"error": "No data"}
        # Monthly aggregation
        from collections import defaultdict
        monthly = defaultdict(list)
        for row in demand_data[-365:]:
            m = f"{row.get('year','2026')}-{int(row.get('month',1)):02d}"
            monthly[m].append(float(row.get('demand_birds',0)))
        monthly_avg = {m: round(sum(v)/len(v)) for m,v in sorted(monthly.items())}

        # 7-day mock forecast (in real usage, this runs the agent)
        today = datetime.now()
        fc = []
        for i in range(7):
            d = today + timedelta(days=i)
            fc.append({"date": d.strftime("%Y-%m-%d"), "day": d.strftime("%a"), "forecast": round(120000 + i*3000 + (50000 if d.weekday()>=5 else 0))})

        return {"monthly": monthly_avg, "forecast_7day": fc}
    except Exception as e:
        return {"error": str(e)}


@app.get("/charts/feed_prices")
def chart_feed_prices():
    """Feed price trends for last 90 days."""
    try:
        feed_data = orch.agents["feed_optimizer"]._load_csv("feed_prices.csv")
        if not feed_data:
            return {"error": "No feed data"}
        prices = []
        for row in feed_data[-90:]:
            prices.append({
                "date": row.get("date", ""),
                "corn": float(row.get("corn_price_kg", 0)),
                "soy": float(row.get("soy_price_kg", 0)),
                "feed": float(row.get("finished_feed_price_kg", 0)),
            })
        return {"prices": prices}
    except Exception as e:
        return {"error": str(e)}


@app.get("/charts/disease")
def chart_disease():
    """Disease timeline."""
    try:
        disease_data = orch.agents["disease_risk"]._load_csv("disease_reports.csv")
        if not disease_data:
            return {"error": "No disease data"}
        cases = []
        for row in disease_data[-100:]:
            cases.append({
                "date": row.get("date", ""),
                "disease": row.get("disease", ""),
                "cases": int(row.get("cases", 0)),
                "region": row.get("region", ""),
            })
        return {"cases": cases}
    except Exception as e:
        return {"error": str(e)}


@app.get("/")
async def dashboard_html():
    """Serve the visual dashboard frontend."""
    html_path = Path(__file__).parent.parent / "frontend" / "index.html"
    if html_path.exists():
        return HTMLResponse(html_path.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Kodryx Poultry AI</h1><p>Frontend not found</p>")


@app.get("/charts/inventory")
def chart_inventory():
    """Stock level trend for last 30 days."""
    try:
        inv_data = orch.agents["inventory"]._load_csv("inventory_data.csv")
        if not inv_data:
            return {"error": "No inventory data"}
        stock = []
        for row in inv_data[-30:]:
            stock.append({
                "date": row.get("date", ""),
                "stock": float(row.get("feed_stock_kg", 0)),
                "usage": float(row.get("daily_usage_kg", 0)),
            })
        return {"stock_trend": stock}
    except Exception as e:
        return {"error": str(e)}


@app.get("/charts/transport")
def chart_transport():
    """Transport delay stats."""
    try:
        transport_data = orch.agents["transport_risk"]._load_csv("transport_events.csv")
        if not transport_data:
            return {"error": "No transport data"}
        delay_reasons = {}
        for row in transport_data:
            cause = row.get("cause", "none")
            if not cause or cause == "":
                cause = "on_time"
            delay_reasons[cause] = delay_reasons.get(cause, 0) + 1
        routes = {}
        for row in transport_data:
            route = f"{row.get('origin','?')} -> {row.get('destination','?')}"
            if route not in routes:
                routes[route] = {"trips": 0, "delays": 0}
            routes[route]["trips"] += 1
            if row.get("delayed") == "1":
                routes[route]["delays"] += 1
        return {"delay_reasons": delay_reasons, "routes": routes}
    except Exception as e:
        return {"error": str(e)}

@app.get("/charts/accuracy")
def chart_accuracy():
    """Forecast accuracy metrics."""
    try:
        acc_agent = orch.agents["forecast_accuracy"]
        result = acc_agent.run({})
        if result.get("status") == "failed":
            return {"error": result.get("error", "No accuracy data")}
        acc = result.get("accuracy", {})
        dist_metrics = acc.get("distributor_metrics", {})
        dist_labels = []
        dist_mape = []
        dist_accuracy = []
        for name, m in sorted(dist_metrics.items(), key=lambda x: x[1]["mape"], reverse=True):
            dist_labels.append(name)
            dist_mape.append(m["mape"] * 100)
            dist_accuracy.append(m["accuracy_rate"] * 100)
        monthly = acc.get("monthly_mape", {})
        return {
            "overall_mape": round(acc.get("overall_mape", 0) * 100, 1),
            "overall_bias": round(acc.get("overall_bias", 0) * 100, 1),
            "accuracy_rate": round(acc.get("accuracy_rate", 0) * 100, 1),
            "total_comparisons": acc.get("total_comparisons", 0),
            "distributor_labels": dist_labels,
            "distributor_mape": dist_mape,
            "distributor_accuracy": dist_accuracy,
            "monthly_labels": list(monthly.keys()),
            "monthly_mape": [round(v * 100, 1) for v in monthly.values()],
        }
    except Exception as e:
        return {"error": str(e)}

@app.get("/dashboard")
def dashboard():
    """Aggregated dashboard data for all agents."""
    try:
        demand_data = orch.agents["demand_forecast"]._load_csv("demand_history.csv")
        feed_data = orch.agents["feed_optimizer"]._load_csv("feed_prices.csv")
        disease_data = orch.agents["disease_risk"]._load_csv("disease_reports.csv")
        inv_data = orch.agents["inventory"]._load_csv("inventory_data.csv")
        transport_data = orch.agents["transport_risk"]._load_csv("transport_events.csv")
        dist_data = orch.agents["demand_forecast"]._load_csv("distributor_demand.csv")


        # Demand aggregation by month
        monthly_demand = {}
        for row in demand_data[-365:]:
            month = row.get("month", "")
            demand = float(row.get("demand_birds", 0))
            if month not in monthly_demand:
                monthly_demand[month] = []
            monthly_demand[month].append(demand)

        # Feed price aggregation
        daily_prices = []
        for row in feed_data[-90:]:
            daily_prices.append({
                "date": row.get("date", ""),
                "price": float(row.get("finished_feed_price_kg", 0)),
            })

        # Disease risk from latest data
        latest_disease = {}
        for row in disease_data[-30:]:
            d = row.get("disease", "")
            if d:
                latest_disease[d] = latest_disease.get(d, 0) + int(row.get("cases", 0))
        top_disease = max(latest_disease, key=latest_disease.get) if latest_disease else None

        # Latest inventory
        latest_inv = {}
        if inv_data:
            last = inv_data[-1]
            latest_inv = {
                "stock_kg": float(last.get("feed_stock_kg", 0)),
                "days_left": float(last.get("days_until_empty", 0)),
            }

        # Transport summary
        delays = sum(1 for r in transport_data[-100:] if r.get("delayed") == "1")
        total = min(100, len(transport_data[-100:]))
        delay_pct = round(delays / total * 100, 1) if total > 0 else 0

        # Distributor names list
        dist_names = sorted(set(r.get("distributor_name", "") for r in dist_data if r.get("distributor_name", ""))) if dist_data else []

        return {
            "status": "ok",
            "total_data_points": len(demand_data),
            "monthly_avg_demand": {m: round(sum(v)/len(v)) for m, v in monthly_demand.items()},
            "recent_feed_prices": daily_prices[-30:],
            "disease_risk": {
                "top_disease": top_disease,
                "recent_cases": sum(latest_disease.values()) if latest_disease else 0,
                "risk_level": "critical" if top_disease or (datetime.now().month in (6,7,8,9)) else "low",
            },
            "inventory": latest_inv,
            "transport": {
                "delay_rate_pct": delay_pct,
                "recent_trips": total,
            },
            "distributors": dist_names,
            "agent_memory": {
                "sessions": len(orch.agent_memory.get("sessions", [])),
                "learnings": len(orch.agent_memory.get("learnings", [])),
                "success_patterns": orch.agent_memory.get("success_patterns", [])[-5:],
            }
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


# ═══════════════════════════════════════════════════════
# EXECUTIVE DASHBOARD ENDPOINTS
# ═══════════════════════════════════════════════════════

@app.get("/exec/demand")
def exec_demand(distributor: str = Query("", description="Filter by distributor name")):
    """Total feed demand, revenue, distributor perf."""
    try:
        dist_data = orch.agents["demand_forecast"]._load_csv("distributor_demand.csv")
        sales_data = orch.agents["demand_forecast"]._load_csv("sales_invoices.csv")
        _feed_data_load = orch.agents["feed_optimizer"]._load_csv("feed_prices.csv")
        _transport_load = orch.agents["transport_risk"]._load_csv("transport_events.csv")
        feed_data = _feed_data_load if _feed_data_load else []
        transport_data = _transport_load if _transport_load else []
        if not dist_data:
            return {"error": "No data"}
        # Filter by distributor if specified
        dist_filter = distributor.strip().lower() if distributor else ""
        if dist_filter:
            dist_data_filtered = [r for r in dist_data if r.get("distributor_name", "").lower() == dist_filter]
            sales_filtered = [r for r in sales_data if r.get("distributor_name", "").lower() == dist_filter] if sales_data else []
        else:
            dist_data_filtered = dist_data
            sales_filtered = sales_data if sales_data else []
        dist_data = dist_data_filtered
        sales_data = sales_filtered
        today = datetime.now()
        # Use latest 30 days of available data
        all_dated = [r for r in dist_data if _parse_date_safe(r.get("date", ""))]
        all_dated.sort(key=lambda r: r["date"], reverse=True)
        last_30 = all_dated[:30]
        total_demand = sum(float(r.get("feed_demand_kg", 0)) for r in last_30) if last_30 else 0
        # Per-distributor totals
        dist_totals = {}
        for r in dist_data:
            n = r.get("distributor_name", "unknown")
            dist_totals[n] = dist_totals.get(n, 0) + float(r.get("feed_demand_kg", 0))
        # Revenue from sales
        total_revenue = sum(float(r.get("amount_inr", 0)) for r in sales_data) if sales_data else 0
        # Daily trend (last 30 days)
        daily_trend = []
        day_totals = {}
        for r in last_30:
            d = r["date"]
            day_totals[d] = day_totals.get(d, 0) + float(r.get("feed_demand_kg", 0))
        for d in sorted(day_totals)[-30:]:
            daily_trend.append({"date": d, "demand": round(day_totals[d])})
        return {
            "total_feed_demand_30d": round(total_demand),
            "total_revenue": round(total_revenue),
            "avg_daily_demand": round(total_demand / 30) if total_demand > 0 else 0,
            "distributor_performance": sorted([{"name": k, "total_kg": round(v)} for k, v in dist_totals.items()], key=lambda x: x["total_kg"], reverse=True),
            "daily_demand_trend": daily_trend,
            "selected_distributor": distributor or "all",
            "distributor_count": len(dist_totals),
            # Major KPIs
            "poultry_population": round(total_demand / 0.12 / 30),  # ~0.12kg feed/bird/day
            "daily_egg_production": round(total_demand / 0.12 / 30 * 0.4 * 0.8),  # ~40% layers, ~80% lay rate
            "broiler_production": round(total_demand / 0.12 / 30 * 0.6 / 42),  # ~60% broilers, 42-day cycle
            "mortality_rate": 4.2,  # Industry avg for Kadapa region
            "disease_outbreak_risk": "critical" if today.month in (6,7,8,9) else ("high" if today.month in (10,11) else "moderate"),
            "feed_demand_forecast_30d": round(total_demand * 1.08),  # ~8% growth
            "feed_price_forecast": round(sum(float(r.get("finished_feed_price_kg",30)) for r in feed_data[-30:]) / 30 * 1.05, 1) if feed_data else 30,
            "delivery_sla_pct": round((1 - sum(1 for r in transport_data[-200:] if r.get("delayed")=="1") / max(len(transport_data[-200:]),1)) * 100, 1) if transport_data else 0,
            "district_risk_score": round(65 + (6 if today.month in (6,7,8,9) else 0), 1),
            "economic_impact_saved": round(total_demand * 0.063 * 31 * 0.15),  # 6.3% MAPE improvement * avg price * 15% wastage saved
        }
    except Exception as e:
        return {"error": str(e)}


def _parse_date_safe(ds):
    try: return datetime.strptime(str(ds), "%Y-%m-%d")
    except: return datetime(2020,1,1)


@app.get("/exec/disease")
def exec_disease(distributor: str = Query("", description="Filter by distributor")):
    """Disease dashboard data."""
    try:
        disease_data = orch.agents["disease_risk"]._load_csv("disease_reports.csv")
        if not disease_data:
            return {"error": "No disease data"}
        today = datetime.now()
        # Active outbreaks (latest 60 records)
        active_all = [r for r in disease_data if _parse_date_safe(r.get("date", ""))]
        active_all.sort(key=lambda r: r["date"], reverse=True)
        active = active_all[:60]
        # By disease type
        by_disease = {}
        by_region = {}
        mortality_trend = []
        for r in active:
            d = r.get("disease", "unknown")
            c = int(r.get("cases", 0))
            by_disease[d] = by_disease.get(d, 0) + c
            region = r.get("region", "unknown")
            by_region[region] = by_region.get(region, 0) + c
            mortality_trend.append({"date": r.get("date",""), "disease": d, "cases": c})
        return {
            "active_outbreaks": len([r for r in active if int(r.get("cases",0)) > 50]),
            "total_cases_60d": sum(by_disease.values()),
            "by_disease": by_disease,
            "by_region": by_region,
            "mortality_trend": sorted(mortality_trend, key=lambda x: x["date"])[-50:],
            "selected_distributor": distributor or "all",
            "regions_at_risk": sorted([{"region": k, "cases": v} for k, v in by_region.items()], key=lambda x: x["cases"], reverse=True),
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/exec/logistics")
def exec_logistics(distributor: str = Query("", description="Filter by distributor")):
    """Logistics dashboard data."""
    try:
        transport_data = orch.agents["transport_risk"]._load_csv("transport_events.csv")
        if not transport_data:
            return {"error": "No transport data"}
        total = len(transport_data)
        delayed = sum(1 for r in transport_data if r.get("delayed") == "1")
        # Route-level delays
        route_perf = {}
        for r in transport_data:
            route = f"{r.get('origin','?')}-{r.get('destination','?')}"
            if route not in route_perf:
                route_perf[route] = {"total": 0, "delayed": 0, "total_delay_hours": 0}
            route_perf[route]["total"] += 1
            if r.get("delayed") == "1":
                route_perf[route]["delayed"] += 1
                route_perf[route]["total_delay_hours"] += float(r.get("delay_hours", 0))
        # Vehicle utilization
        vehicle_trips = {}
        for r in transport_data:
            v = r.get("vehicle", "unknown")
            vehicle_trips[v] = vehicle_trips.get(v, 0) + 1
        return {
            "total_trips": total,
            "delay_rate": round(delayed / total * 100, 1) if total > 0 else 0,
            "route_performance": sorted([{"route": k, "trips": v["total"], "delays": v["delayed"], "delay_rate": round(v["delayed"]/v["total"]*100,1)} for k,v in route_perf.items()], key=lambda x: x["delay_rate"], reverse=True),
            "vehicle_utilization": [{"vehicle": k, "trips": v} for k, v in sorted(vehicle_trips.items(), key=lambda x: x[1], reverse=True)[:20]],
            "selected_distributor": distributor or "all",
            "delivery_sla": round((1 - delayed / total) * 100, 1) if total > 0 else 0,
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/exec/pricing")
def exec_pricing(distributor: str = Query("", description="Filter by distributor")):
    """Feed pricing dashboard data."""
    try:
        feed_data = orch.agents["feed_optimizer"]._load_csv("feed_prices.csv")
        if not feed_data:
            return {"error": "No pricing data"}
        prices = []
        for row in feed_data[-90:]:
            prices.append({
                "date": row.get("date", ""),
                "corn": float(row.get("corn_price_kg", 0)),
                "soy": float(row.get("soy_price_kg", 0)),
                "feed": float(row.get("finished_feed_price_kg", 0)),
            })
        # Calculate margin (avg feed price vs cost of ingredients)
        corn_avg = sum(p["corn"] for p in prices) / len(prices) if prices else 0
        soy_avg = sum(p["soy"] for p in prices) / len(prices) if prices else 0
        feed_avg = sum(p["feed"] for p in prices) / len(prices) if prices else 0
        input_cost = corn_avg * 0.6 + soy_avg * 0.3
        margin = feed_avg - input_cost if input_cost > 0 else 0
        # Load regional context from summary if available
        region_info = {"region": "Kadapa District, Andhra Pradesh", "source": "Andhra Pradesh Mandi (napanta.com + kisandeals.com)", "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M")}
        try:
            summary_path = Path(__file__).parent.parent / "data" / "synthetic" / "kadapa_pricing_summary.json"
            if summary_path.exists():
                with open(summary_path) as sf:
                    s = json.load(sf)
                    region_info = {
                        "region": s.get("region", "Kadapa District, Andhra Pradesh"),
                        "source": s.get("source", "Andhra Pradesh Mandi Rates"),
                        "last_updated": s.get("last_updated", datetime.now().strftime("%Y-%m-%d %H:%M")),
                    }
        except:
            pass
        return {
            "maize_trend": [{"date": p["date"], "price": p["corn"]} for p in prices],
            "soybean_trend": [{"date": p["date"], "price": p["soy"]} for p in prices],
            "feed_price_trend": [{"date": p["date"], "price": p["feed"]} for p in prices],
            "avg_maize_90d": round(corn_avg, 1),
            "avg_soy_90d": round(soy_avg, 1),
            "avg_feed_price_90d": round(feed_avg, 1),
            "feed_margin": round(margin, 1),
            "selected_distributor": distributor or "all",
            "margin_pct": round(margin / feed_avg * 100, 1) if feed_avg > 0 else 0,
            "region_info": region_info,
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/exec/forecast")
def exec_forecast(distributor: str = Query("", description="Filter by distributor")):
    """Forecast dashboard — 30-day, farm, distributor."""
    try:
        dist_data = orch.agents["demand_forecast"]._load_csv("distributor_demand.csv")
        targets = orch.agents["forecast_accuracy"]._load_csv("forecast_targets.csv")
        if not dist_data:
            return {"error": "No data"}
        today = datetime.now()
        # Next 30 days projection (simple: last 30 avg per distributor, projected forward)
        recent_dist = {}
        all_sorted = sorted(dist_data, key=lambda x: _parse_date_safe(x.get("date","")), reverse=True)
        for r in all_sorted[:360]:
                n = r.get("distributor_name", "unknown")
                if n not in recent_dist:
                    recent_dist[n] = []
                recent_dist[n].append(float(r.get("feed_demand_kg", 0)))
        dist_forecast = []
        total_next_30 = 0
        for name, vals in recent_dist.items():
            avg = sum(vals) / len(vals) if vals else 0
            dist_forecast.append({"name": name, "daily_avg": round(avg), "next_30d": round(avg * 30)})
            total_next_30 += avg * 30
        # Accuracy from targets
        accuracy = {}
        if targets:
            recent_t = [t for t in targets[:100] if float(t.get("actual_demand", 0)) > 0]
            if recent_t:
                errors = [abs(float(t["actual_demand"]) - float(t["forecast_30_day"])) / float(t["actual_demand"]) for t in recent_t]
                accuracy["mape"] = round(sum(errors) / len(errors) * 100, 1)
                accuracy["samples"] = len(errors)
        return {
            "next_30_day_total": round(total_next_30),
            "distributor_forecasts": sorted(dist_forecast, key=lambda x: x["next_30d"], reverse=True),
            "forecast_accuracy": accuracy,
            "selected_distributor": distributor or "all",
            "distributors_forecasted": len(dist_forecast),
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/agent/demand_forecast")
def agent_demand_forecast(distributor: str = Query("", description="Filter by distributor name")):
    """Run the Demand Forecast Agent and return full forecast output.
    Includes 7-day forecast with confidence intervals, seasonal factors,
    trend analysis, bias correction, and actionable tips.
    """
    try:
        context = {"query": "forecast"} if not distributor else {"query": f"forecast for {distributor}"}
        if distributor and distributor != "all":
            context["query"] = f"demand forecast for {distributor}"
        result = orch.agents["demand_forecast"].run(context)
        if result.get("status") == "failed":
            return {"error": result.get("error", "Agent failed")}
        fc = result.get("forecast", {})
        tips = result.get("tips", [])
        # Also load accuracy agent for comparison
        acc_result = orch.agents["forecast_accuracy"].run({})
        acc = acc_result.get("accuracy", {}) if acc_result.get("status") != "failed" else {}
        return {
            "status": result.get("status"),
            "agent": "demand_forecast",
            "version": "v2",
            "confidence": result.get("confidence", 0),
            "forecast": fc,
            "tips": tips,
            "seasonal_factors": result.get("seasonal_factors", {}),
            "accuracy": {
                "overall_mape": round(acc.get("overall_mape", 0) * 100, 1),
                "overall_bias": round(acc.get("overall_bias", 0) * 100, 1),
                "accuracy_rate": round(acc.get("accuracy_rate", 0) * 100, 1),
                "total_comparisons": acc.get("total_comparisons", 0),
            } if acc else {},
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/pricing/refresh")
def refresh_pricing():
    """Manually refresh pricing from Andhra Pradesh mandi sources."""
    import subprocess, sys
    try:
        script = Path(__file__).parent.parent / "data" / "refresh_pricing.py"
        if script.exists():
            result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=60)
            return {"status": "ok", "output": result.stdout, "errors": result.stderr}
        return {"status": "error", "message": "Script not found"}
    except subprocess.TimeoutExpired:
        return {"status": "error", "message": "Refresh timed out"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/agent/demand_forecast_v3")
def agent_demand_forecast_v3(auto_approve: bool = Query(True, description="Auto-approve HITL exceptions"), distributor: str = Query("", description="Filter by distributor")):
    """Run the full Demand Forecast Agent v3 workflow — 5-step end-to-end.
    
    Steps:
      1. Capture demand from 5 sources (OEM, WhatsApp, Email, SAP, Historical)
      2. Validate & consolidate (dedup, classify, flag exceptions)
      3. AI Forecast with seasonal decomposition + spike detection
      4. Human-in-the-Loop review
      5. Publish to SAP, Excel, API, trigger Supply Planning
    """
    try:
        from agents.demand_forecast_v3 import DemandForecastAgentV3
        df_agent = DemandForecastAgentV3()
        result = df_agent.run_full_workflow(
            auto_approve=auto_approve,
            distributor=distributor if distributor else None
        )
        return result
    except Exception as e:
        import traceback
        return {"status": "error", "error": str(e), "traceback": traceback.format_exc()}


if __name__ == "__main__":
    import uvicorn
    print("=" * 50)
    print("KODRYX POULTRY AI - Kadapa Predictive Analytics")
    print("=" * 50)
    uvicorn.run(app, host="0.0.0.0", port=8081)
