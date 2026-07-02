#!/usr/bin/env python3
"""
VISION MODULE — Analyze bird health, feed quality, and farm conditions from images.
Uses Gemini Vision API for analysis with poultry-specific prompting.
"""

import os, json, base64
from pathlib import Path


class VisionAnalyzer:
    """
    Analyzes images related to poultry:
    - Bird photos -> health assessment (disease symptoms, body condition)
    - Feed photos -> quality check (mold, contamination, particle size)
    - Farm photos -> environment check (litter, ventilation, density)
    """

    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY", "")
        self.enabled = bool(self.api_key)

    def analyze(self, image_path, context=""):
        """
        Analyze an image. Returns structured analysis.
        Works with Gemini Vision or falls back to heuristic analysis.
        """
        if not os.path.exists(image_path):
            return {"error": "Image not found", "analyzed": False}

        if self.enabled and os.getenv("USE_GEMINI_VISION", "0") == "1":
            return self._analyze_with_gemini(image_path, context)
        else:
            return self._analyze_basic(image_path, context)

    def _analyze_with_gemini(self, image_path, context):
        """Use Gemini Vision for analysis."""
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)

            model = genai.GenerativeModel("gemini-2.0-flash")

            with open(image_path, "rb") as f:
                image_data = f.read()

            prompt = f"""You are a poultry veterinarian. Analyze this image for poultry health and farm quality.

Context: {context or 'General inspection'}

Provide:
1. What type of image (bird, feed, farm)
2. If bird: visible symptoms, body condition, comb color, feather quality
3. If feed: color, texture, visible contamination
4. If farm: litter condition, ventilation, bird density
5. Health risk assessment (low/medium/high)
6. Recommendations in simple farming language

Respond in JSON format with keys: image_type, observations, risk_level, recommendations
"""

            response = model.generate_content([prompt, {"mime_type": "image/jpeg", "data": image_data}])
            text = response.text

            # Try to parse JSON from response
            try:
                result = json.loads(text)
            except:
                result = {"raw_analysis": text, "analyzed": True}

            result["analyzed"] = True
            result["method"] = "gemini_vision"
            return result

        except ImportError:
            return {"error": "google-generativeai not installed", "analyzed": False}
        except Exception as e:
            return {"error": str(e), "analyzed": False}

    def _analyze_basic(self, image_path, context):
        """Basic image analysis (file metadata + filename context)."""
        stat = os.stat(image_path)
        size_kb = stat.st_size / 1024

        filename = os.path.basename(image_path).lower()

        # Heuristics from filename
        observations = []
        if "sick" in filename or "dead" in filename:
            observations.append("Possible disease investigation")
        elif "feed" in filename:
            observations.append("Feed quality inspection")
        elif "farm" in filename or "shed" in filename:
            observations.append("Farm environment check")
        else:
            observations.append("General bird inspection")

        return {
            "analyzed": True,
            "method": "basic",
            "image_type": "unknown",
            "file_size_kb": round(size_kb, 1),
            "observations": observations,
            "risk_level": "unknown",
            "recommendations": ["Upload clearer image or configure Gemini API key for detailed vision analysis"],
            "note": "Basic analysis mode. Set GEMINI_API_KEY and USE_GEMINI_VISION=1 for AI-powered visual analysis.",
        }
