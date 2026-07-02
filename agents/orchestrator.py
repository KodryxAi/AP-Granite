#!/usr/bin/env python3
"""
Multi-Agent Orchestrator — PRC-RSN-PLN-EXE-RFL-ADP-MET Loop

The orchestrator maintains the full agentic cycle:
  Perceive -> Reason -> Plan -> Execute -> Reflect -> Adapt -> Meta-learn

Each run logs to memory/ for continuous improvement.
"""

import os, sys, json, time, hashlib
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent))
load_dotenv(os.path.join(Path(__file__).parent.parent, "backend", ".env"))

from agents.base_agent import BaseAgent
from agents.demand_forecast import DemandForecastAgent
from agents.feed_optimizer import FeedOptimizerAgent
from agents.transport_risk import TransportRiskAgent
from agents.disease_risk import DiseaseRiskAgent
from agents.market_price import MarketPriceAgent
from agents.market_price import InventoryAgent
from agents.forecast_accuracy import ForecastAccuracyAgent
from rag.retriever import RAGRetriever
from vision.analyzer import VisionAnalyzer
from voice.speech_to_text import SpeechToText
from voice.text_to_speech import TextToSpeech


class AgentOrchestrator:
    """
    Full PRC-RSN-PLN-EXE-RFL-ADP-MET cycle.

    State flow:
      PERCEIVE -> REASON -> PLAN -> EXECUTE -> REFLECT -> ADAPT -> META_LEARN -> [loop]
    """

    STATE_PERCEIVE   = "PERCEIVE"
    STATE_REASON     = "REASON"
    STATE_PLAN       = "PLAN"
    STATE_EXECUTE    = "EXECUTE"
    STATE_REFLECT    = "REFLECT"
    STATE_ADAPT      = "ADAPT"
    STATE_META_LEARN = "META_LEARN"
    STATE_DONE       = "DONE"

    def __init__(self, memory_dir=None, data_dir=None):
        self.memory_dir = Path(memory_dir or os.path.join(Path(__file__).parent.parent, "memory"))
        self.data_dir = Path(data_dir or os.path.join(Path(__file__).parent.parent, "data", "synthetic"))
        self.memory_dir.mkdir(parents=True, exist_ok=True)

        # Load agent memory
        self.agent_memory = self._load_memory()

        # State
        self.state = self.STATE_PERCEIVE
        self.session_id = datetime.now().strftime("session_%Y%m%d_%H%M%S")
        self.cycle_count = 0
        self.max_cycles = 15  # safety limit per invocation (7 states per full PRC->MET cycle)

        # Perceived context
        self.context = {}
        self.input_text = ""
        self.input_media_path = ""  # For vision input
        self.input_voice_path = ""  # For voice input
        self.user_lang = "en"

        # Reason output
        self.analysis = {}

        # Plan
        self.planned_agents = []

        # Execute results
        self.results = {}

        # Reflection
        self.reflection = {}

        # Adaptation
        self.adaptations = []

        # Active agents
        self.agents = self._init_agents()

        # RAG
        self.rag = RAGRetriever()

        # Vision
        self.vision = VisionAnalyzer()

        # Voice
        self.stt = SpeechToText()
        self.tts = TextToSpeech()

    def _load_memory(self):
        mem_file = self.memory_dir / "agent_memory.json"
        if mem_file.exists():
            with open(mem_file) as f:
                return json.load(f)
        return {
            "sessions": [],
            "learnings": [],
            "mistakes": [],
            "success_patterns": [],
            "performance": {"avg_accuracy": 0.0, "n_sessions": 0},
        }

    def _save_memory(self):
        mem_file = self.memory_dir / "agent_memory.json"
        self.agent_memory["performance"]["n_sessions"] = len(self.agent_memory["sessions"])
        with open(mem_file, "w") as f:
            json.dump(self.agent_memory, f, indent=2, default=str)

    def _init_agents(self):
        return {
            "demand_forecast": DemandForecastAgent(self.data_dir, self.memory_dir),
            "feed_optimizer": FeedOptimizerAgent(self.data_dir, self.memory_dir),
            "transport_risk": TransportRiskAgent(self.data_dir, self.memory_dir),
            "disease_risk": DiseaseRiskAgent(self.data_dir, self.memory_dir),
            "market_price": MarketPriceAgent(self.data_dir, self.memory_dir),
            "inventory": InventoryAgent(self.data_dir, self.memory_dir),
            "forecast_accuracy": ForecastAccuracyAgent(self.data_dir, self.memory_dir),
        }

    # ═══════════════════════════════════════════════════════
    # PUBLIC ENTRY POINT
    # ═══════════════════════════════════════════════════════

    def process_query(self, text="", media_path="", voice_path="", lang="hien"):
        """
        Main entry: user query in -> structured response out.
        Runs the full PRC->META_LEARN cycle.
        """
        self.input_text = text
        self.input_media_path = media_path
        self.input_voice_path = voice_path
        self.user_lang = lang
        self.session_id = datetime.now().strftime("session_%Y%m%d_%H%M%S")
        self.state = self.STATE_PERCEIVE
        self.cycle_count = 0

        # Handle voice input
        if voice_path and os.path.exists(voice_path):
            self.input_text = self.stt.transcribe(voice_path, lang)
            self.context["voice_input"] = True

        # Handle vision input
        if media_path and os.path.exists(media_path):
            vision_result = self.vision.analyze(media_path, self.input_text)
            self.context["vision_result"] = vision_result

        while self.state != self.STATE_DONE and self.cycle_count < self.max_cycles:
            self.cycle_count += 1
            self._run_cycle()

        # Session already logged in _meta_learn

        # Final response
        return self._build_response()

    def _run_cycle(self):
        """Advance one step in the cycle."""
        if self.state == self.STATE_PERCEIVE:
            self._perceive()
        elif self.state == self.STATE_REASON:
            self._reason()
        elif self.state == self.STATE_PLAN:
            self._plan()
        elif self.state == self.STATE_EXECUTE:
            self._execute()
        elif self.state == self.STATE_REFLECT:
            self._reflect()
        elif self.state == self.STATE_ADAPT:
            self._adapt()
        elif self.state == self.STATE_META_LEARN:
            self._meta_learn()

    # ═══════════════════════════════════════════════════════
    # CYCLE STAGES
    # ═══════════════════════════════════════════════════════

    def _perceive(self):
        """PRC: Gather all available data + context."""
        start = time.time()
        ctx = {
            "query": self.input_text,
            "has_media": bool(self.input_media_path),
            "has_voice": bool(self.input_voice_path),
            "language": self.user_lang,
            "timestamp": datetime.now().isoformat(),
        }

        # Load latest data snapshots
        ctx["data_available"] = self._list_available_data()

        # If time-bound query, parse date window
        ctx["date_window"] = self._parse_date_window(self.input_text)

        # RAG context from knowledge base
        rag_results = self.rag.query(self.input_text, top_k=3)
        ctx["knowledge_context"] = rag_results

        self.context = ctx
        self.state = self.STATE_REASON
        self._log("PERCEIVE", f"Context gathered: {len(ctx['data_available'])} datasets, {len(rag_results)} KB hits", time.time() - start)

    def _reason(self):
        """RSN: Analyze query, determine intent, identify key factors."""
        start = time.time()
        query = self.input_text.lower()

        # Intent classification
        intents = []
        if any(w in query for w in ["demand", "forecast", "kira", "need", "kab", "kitna", "birds"]):
            intents.append("demand_forecast")
        if any(w in query for w in ["accuracy", "error", "mape", "correct", "galat", "sahi", "kitna sahi", "feedback"]):
            intents.append("forecast_accuracy")
        if any(w in query for w in ["feed", "daana", "charah", "order", "stock", "reorder", "kharid"]):
            intents.append("feed_optimizer")
        if any(w in query for w in ["transport", "truck", "delay", "road", "route", "late", "der"]):
            intents.append("transport_risk")
        if any(w in query for w in ["disease", "bimari", "rogi", "death", "flu", "vaccine", "tikakaran"]):
            intents.append("disease_risk")
        if any(w in query for w in ["price", "market", "rate", "bhav", "cost", "mahanga"]):
            intents.append("market_price")
        if any(w in query for w in ["inventory", "stock", "storage", "baki", "how much left"]):
            intents.append("inventory")
        if any(w in query for w in ["compare", "kya better", "analysis", "overall", "report", "summary", "sab", "poora"]):
            intents = ["demand_forecast", "feed_optimizer", "transport_risk", "disease_risk", "market_price", "inventory"]

        if not intents:
            intents = ["demand_forecast"]

        # Determine urgency
        urgent_keywords = ["urgent", "emergency", "immediately", "jaldi", "abhi", "fast"]
        is_urgent = any(w in query for w in urgent_keywords)

        self.analysis = {
            "intents": intents,
            "is_urgent": is_urgent,
            "complexity": "full" if len(intents) > 2 else "simple",
            "requires_rag": True,
            "requires_vision": bool(self.context.get("vision_result")),
        }
        self.state = self.STATE_PLAN
        self._log("REASON", f"Intents: {intents}, Urgent: {is_urgent}", time.time() - start)

    def _plan(self):
        """PLN: Decide which agents to activate and in what order."""
        start = time.time()
        self.planned_agents = []

        intents = self.analysis["intents"]
        is_urgent = self.analysis["is_urgent"]

        # Prioritize
        for intent in intents:
            if intent in self.agents:
                agent = self.agents[intent]
                priority = agent.get_priority(self.context)
                self.planned_agents.append((intent, priority))

        # Sort by priority (higher first)
        self.planned_agents.sort(key=lambda x: x[1], reverse=True)

        # Check RAG context for domain knowledge supplementation
        if self.analysis["requires_rag"] and self.context.get("knowledge_context"):
            self.planned_agents.insert(0, ("rag_supplement", 999))

        self.state = self.STATE_EXECUTE
        self._log("PLAN", f"Planned agents: {[a for a,p in self.planned_agents]}", time.time() - start)

    def _execute(self):
        """EXE: Run each planned agent."""
        start = time.time()
        self.results = {}

        for agent_name, _ in self.planned_agents:
            if agent_name == "rag_supplement":
                self.results["rag_context"] = self.context.get("knowledge_context", [])
                continue
            agent = self.agents[agent_name]
            try:
                result = agent.run(self.context)
                self.results[agent_name] = result
            except Exception as e:
                self.results[agent_name] = {"error": str(e)}
                self._log("EXECUTE", f"Agent {agent_name} failed: {e}", 0)

        self.state = self.STATE_REFLECT
        self._log("EXECUTE", f"Ran {len(self.results)} agents", time.time() - start)

    def _reflect(self):
        """RFL: Evaluate quality of results, detect errors, check confidence."""
        start = time.time()
        issues = []
        successes = []

        for agent_name, result in self.results.items():
            if isinstance(result, list):
                successes.append(agent_name)
                continue
            if isinstance(result, str):
                successes.append(agent_name)
                continue
            if "error" in result:
                issues.append(f"{agent_name}: execution error")
            elif result.get("status") == "failed":
                issues.append(f"{agent_name}: returned failure")
            elif result.get("confidence", 1.0) < 0.3:
                issues.append(f"{agent_name}: low confidence ({result['confidence']})")
            else:
                successes.append(agent_name)

        # Cross-check results for consistency
        if "demand_forecast" in self.results and "feed_optimizer" in self.results:
            df = self.results["demand_forecast"]
            fo = self.results["feed_optimizer"]
            if df.get("forecast") and fo.get("recommended_order"):
                # Basic sanity: if demand is up, order should increase
                if df["forecast"].get("trend") == "up" and fo.get("order_urgency") == "low":
                    issues.append("Inconsistent: demand up but order urgency low")

        self.reflection = {
            "issues": issues,
            "successes": successes,
            "needs_retry": len(issues) > 0 and len(successes) == 0,
            "confidence": 1.0 - (len(issues) * 0.15),
        }

        self.state = self.STATE_ADAPT
        self._log("REFLECT", f"Issues: {issues}, Confidence: {self.reflection['confidence']:.2f}", time.time() - start)

    def _adapt(self):
        """ADP: Adjust based on reflection. Retry failed agents with modified params."""
        start = time.time()
        self.adaptations = []

        if self.reflection["needs_retry"] and self.cycle_count < self.max_cycles:
            # Retry failed agents with relaxed parameters
            for issue in self.reflection["issues"]:
                agent_name = issue.split(":")[0].strip()
                if agent_name in self.agents and agent_name not in self.results.get("_retried", []):
                    self.adaptations.append(f"Retrying {agent_name}")
                    try:
                        self.context["_retry_mode"] = True
                        result = self.agents[agent_name].run(self.context, retry=True)
                        self.results[agent_name] = result
                    except Exception as e:
                        self.results[agent_name] = {"error": str(e)}
                        self.adaptations.append(f"Retry failed for {agent_name}: {e}")

        if not self.reflection["needs_retry"] or self.cycle_count >= self.max_cycles:
            self.state = self.STATE_META_LEARN
        else:
            # Go back to reflect to check retry results
            self.state = self.STATE_REFLECT

        self._log("ADAPT", f"Adaptations: {self.adaptations}", time.time() - start)

    def _meta_learn(self):
        """MET: Store learnings from this session. Update performance metrics."""
        start = time.time()
        session_data = {
            "session_id": self.session_id,
            "timestamp": datetime.now().isoformat(),
            "input": self.input_text[:100],
            "intents": self.analysis.get("intents", []),
            "confidence": self.reflection.get("confidence", 0.0),
            "issues": self.reflection.get("issues", []),
            "adaptations": self.adaptations,
            "agents_used": list(self.results.keys()),
            "cycle_count": self.cycle_count,
        }

        # Update agent memory
        self.agent_memory["sessions"].append(session_data)

        # Extract learnings
        if self.reflection.get("confidence", 0) > 0.8:
            pattern = {
                "pattern": f"high_confidence_{'_'.join(self.analysis.get('intents', ['unknown']))}",
                "count": 1,
                "agents": list(self.results.keys()),
            }
            # Merge with existing patterns
            existing = next(
                (p for p in self.agent_memory["success_patterns"]
                 if p["pattern"] == pattern["pattern"]),
                None
            )
            if existing:
                existing["count"] += 1
            else:
                self.agent_memory["success_patterns"].append(pattern)

        if self.reflection.get("issues"):
            for issue in self.reflection["issues"]:
                mistake = {"issue": issue, "session": self.session_id, "timestamp": datetime.now().isoformat()}
                self.agent_memory["mistakes"].append(mistake)

        self._save_memory()
        self.state = self.STATE_DONE
        self._log("META_LEARN", f"Stored learnings. Total sessions: {len(self.agent_memory['sessions'])}", time.time() - start)

    # ═══════════════════════════════════════════════════════
    # RESPONSE BUILDING
    # ═══════════════════════════════════════════════════════

    def _build_response(self):
        """Assemble final response from agent results."""
        result = self.results
        response_parts = []
        has_data = False

        if "demand_forecast" in result:
            df = result["demand_forecast"]
            if df.get("forecast"):
                has_data = True
                fc = df["forecast"]
                response_parts.append(f"[DEMAND FORECAST]")
                if fc.get("next_7_days"):
                    response_parts.append(f"  Next 7 days: {', '.join(f'{d.get('date','')[-5:]}: {int(d.get('demand',0))}' for d in fc['next_7_days'][:7])}")
                if fc.get("trend"):
                    response_parts.append(f"  Trend: {fc['trend']}")
                if fc.get("peak_days"):
                    response_parts.append(f"  Peak: {', '.join(fc['peak_days'][:3])}")

        if "feed_optimizer" in result:
            fo = result["feed_optimizer"]
            if fo.get("recommended_order"):
                has_data = True
                response_parts.append(f"[FEED OPTIMIZATION]")
                response_parts.append(f"  Order: {fo['recommended_order']}")
                if fo.get("quantity_kg"):
                    response_parts.append(f"  Quantity: {fo['quantity_kg']} kg")
                if fo.get("best_price_day"):
                    response_parts.append(f"  Best price day: {fo['best_price_day']}")
                if fo.get("reorder_alert"):
                    response_parts.append(f"  Alert: {fo['reorder_alert']}")

        if "transport_risk" in result:
            tr = result["transport_risk"]
            if tr.get("routes"):
                has_data = True
                response_parts.append(f"[TRANSPORT RISK]")
                for route in tr["routes"][:3]:
                    response_parts.append(f"  {route.get('origin')} -> {route.get('destination')}: {route.get('status','')}")

        if "disease_risk" in result:
            dr = result["disease_risk"]
            if dr.get("risk_level"):
                has_data = True
                response_parts.append(f"[DISEASE RISK]")
                response_parts.append(f"  Risk: {dr['risk_level']}")
                if dr.get("disease"):
                    response_parts.append(f"  Disease: {dr['disease']}")
                if dr.get("recommendation"):
                    response_parts.append(f"  Recommendation: {dr['recommendation']}")

        if "market_price" in result:
            mp = result["market_price"]
            if mp.get("prices"):
                has_data = True
                response_parts.append(f"[MARKET PRICES]")
                for item, price in list(mp["prices"].items())[:4]:
                    response_parts.append(f"  {item}: {price}")

        if "inventory" in result:
            inv = result["inventory"]
            if inv.get("status"):
                has_data = True
                response_parts.append(f"[INVENTORY]")
                response_parts.append(f"  {inv['status']}")

        if "rag_context" in result and result["rag_context"]:
            has_data = True
            response_parts.append(f"\n[KNOWLEDGE REFERENCE]")
            rag_items = result["rag_context"]
            if isinstance(rag_items, list):
                for item in rag_items[:2]:
                    if isinstance(item, dict):
                        response_parts.append(f"  From {item.get('source','KB')}: {item.get('snippet','')[:200]}")

        if not has_data:
            response_parts.append(f"[NO DATA] No predictive data available for this query.")

        # Add meta info
        response_parts.append(f"\n---")
        response_parts.append(f"Orchestrator: {self.cycle_count} cycles | Confidence: {self.reflection.get('confidence',0):.0%} | Session: {self.session_id}")

        return "\n".join(response_parts)

    # ═══════════════════════════════════════════════════════
    # HELPERS
    # ═══════════════════════════════════════════════════════

    def _list_available_data(self):
        datasets = []
        for f in self.data_dir.glob("*.csv"):
            datasets.append(f.stem)
        return datasets

    def _parse_date_window(self, text):
        """Parse query for date references."""
        today = datetime.now()
        text = text.lower()
        if "today" in text or "aaj" in text or "aj" in text:
            return {"start": today, "end": today}
        if "tomorrow" in text or "kal" in text:
            return {"start": today + timedelta(days=1), "end": today + timedelta(days=1)}
        if "week" in text or "hafte" in text or "hapta" in text:
            return {"start": today, "end": today + timedelta(days=7)}
        if "month" in text or "mehina" in text or "mah" in text:
            return {"start": today, "end": today + timedelta(days=30)}
        return {"start": today, "end": today + timedelta(days=7)}

    def _log(self, stage, message, duration):
        ts = datetime.now().strftime("%H:%M:%S")
        print(f"[{ts}] {stage}: {message} ({duration:.2f}s)")


# ── Quick Test ────────────────────────────────────────
if __name__ == "__main__":
    orch = AgentOrchestrator()
    response = orch.process_query("Kal demand kya hai? Feed order karna hai.")
    print("\n" + "=" * 50)
    print("AGENT RESPONSE:")
    print("=" * 50)
    print(response)
