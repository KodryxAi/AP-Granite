# Kodryx Poultry AI
# AI-enabled predictive analytics for Kadapa poultry supply chain

## Quick Start

### 1. Install

```bash
pip install -r requirements.txt
```

### 2. Generate synthetic data

```bash
cd data/synthetic
python generate_data.py
```

### 3. Run the backend

```bash
cd backend
python app.py
# Runs on http://localhost:8080
```

### 4. Open the dashboard

Visit **http://localhost:8080**

### 5. (Optional) Telegram Bot

```bash
# Create bot via @BotFather, get token
cd bot
echo "POULTRY_BOT_TOKEN=your_token" > .env
echo "USE_LOCAL_ORCHESTRATOR=1" >> .env
python telegram_bot.py
```

## Architecture

```
                    ┌───────────────────────────┐
                    │    Multi-Agent Loop        │
                    │ PRC→RSN→PLN→EXE→RFL→ADP→MET│
                    └───────────────────────────┘
                                │
        ┌───────────────────────┼───────────────────────┐
        │                       │                       │
   ┌────▼────┐          ┌──────▼──────┐          ┌─────▼─────┐
   │ RAG     │          │  Agents     │          │ Vision    │
   │ Knowledge│          │             │          │ + Voice   │
   │ Base     │          │ Demand      │          │           │
   │ Disease  │          │ Feed Opt.   │          │ Bird      │
   │ Feed     │          │ Transport   │          │ Health    │
   │ Market   │          │ Disease     │          │ Feed      │
   └─────────┘          │ Market      │          │ Quality   │
                        │ Inventory   │          └───────────┘
                        └─────────────┘
```

## Agent PRC-RSN-PLN-EXE-RFL-ADP-MET Cycle

| Stage | What Happens |
|-------|-------------|
| **PRC** (Perceive) | Gather query, load datasets, check weather/festivals |
| **RSN** (Reason) | Classify intent, determine urgency, identify key factors |
| **PLN** (Plan) | Select agents, set priority order, check RAG context |
| **EXE** (Execute) | Run selected agents with parallel execution |
| **RFL** (Reflect) | Validate results, check confidence, detect errors |
| **ADP** (Adapt) | Retry failed agents with relaxed params |
| **MET** (Meta-learn) | Store session patterns, update success/failure memory |

## Agents

| Agent | Priority | What It Predicts |
|-------|----------|-----------------|
| Demand Forecast | 90 | 7-day demand, trend, peak days |
| Feed Optimizer | 80 | Order quantity, best price day, stockout alerts |
| Disease Risk | 75 | Outbreak probability, risk factors, recommendations |
| Transport Risk | 70 | Route delays, weather impact, alternative routing |
| Market Price | 65 | Feed price trends, ingredient costs |
| Inventory | 60 | Current stock, days until empty, reorder triggers |

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `POST /chat` | Send query → get response |
| `POST /chat_full` | Full response with agent results |
| `POST /analyze_media` | Upload image for vision analysis |
| `POST /transcribe` | Upload audio for transcription |
| `POST /synthesize` | Text → speech |
| `GET /rag_query` | Query knowledge base |
| `GET /dashboard` | Aggregated dashboard data |

## Synthetic Data

Generated at `data/synthetic/`:

| File | Rows | Description |
|------|------|-------------|
| demand_history.csv | 730 | 2 years daily bird demand with festival spikes |
| feed_prices.csv | 730 | Daily corn/soy/finished feed prices |
| weather_data.csv | 730 | Kadapa weather (temp, rain, humidity) |
| disease_reports.csv | 143 | Historical disease outbreaks |
| transport_events.csv | 3650 | Route-level transport delay data |
| inventory_data.csv | 730 | Feed stock levels and reorder events |

## Knowledge Base

`data/knowledge_base/` — Poultry domain knowledge for RAG:

- `poultry_diseases.md` — 8 common diseases with symptoms, treatment, prevention
- `feed_nutrition.md` — Feed types, prices, seasonal dynamics
- `kadapa_mandi.md` — Local market intelligence, festivals, transport routes

## Supported Languages

The bot understands and responds in:
- **Hinglish** (default — Hindi+English mix)
- **Telugu** 
- **Hindi**
- **English**

## Vision & Voice

| Feature | Status | Configure |
|---------|--------|-----------|
| Bird health analysis | Ready | Set `GEMINI_API_KEY` |
| Feed quality check | Ready | Set `GEMINI_API_KEY` |
| Speech-to-text (Telugu/Hinglish) | Ready | Set `GEMINI_API_KEY` |
| Text-to-speech | Ready | Set `GEMINI_API_KEY` |

Without Gemini API key, basic analysis mode and mock transcriptions are used.

## Data Flow

1. User sends query via Telegram/Web
2. Orchestrator runs PRC-RSN-PLN cycle
3. Selected agents EXE their models
4. RAG supplements domain knowledge
5. Results RFL-ADP-MET (retry, adapt, learn)
6. Final response assembled in Hinglish/English
7. Session logged to agent memory for continuous improvement

## Kadapa Reality

This system is calibrated for Kadapa district, AP:
- 5 key regions: Kadapa, Proddatur, Mydukur, Jammalamadugu, Railway Kodur
- Climate: Semi-arid, 28-42C summer, 22-30C winter
- Festival calendar: Sankranti, Ugadi, Diwali, Bakrid
- Transport: NH-40, NH-67, NH-71 with monsoon risks
- Feed: Maize-based, sourced from local mandis and major suppliers
- Disease patterns: Bird flu (Nov-Feb), Gumboro (Mar-Apr), Coccidiosis (monsoon)
