#!/usr/bin/env python3
"""Configuration for poultry scout backend."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data" / "synthetic"
MEMORY_DIR = BASE_DIR / "memory"
KB_DIR = BASE_DIR / "data" / "knowledge_base"

# API keys (from .env or env vars)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# Server
HOST = "0.0.0.0"
PORT = 8080

# Features
ENABLE_VISION = bool(GEMINI_API_KEY)
ENABLE_VOICE = bool(GEMINI_API_KEY)

# Data
MAX_VIDEO_SIZE_MB = 150
