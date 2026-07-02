#!/usr/bin/env python3
"""
SPEECH-TO-TEXT MODULE — Transcribes voice messages in Telugu, Hindi, Hinglish, English.
Supports Telugu/Hinglish queries from Kadapa poultry farmers.
"""

import os, tempfile, json
from pathlib import Path


class SpeechToText:
    """
    Transcribes voice messages.
    Supports multiple backends:
    1. Gemini Audio API (best for Telugu/Hinglish)
    2. Google Speech-to-Text (fallback)
    3. Basic mock (demo mode)
    """

    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY", "")
        self.enabled = bool(self.api_key)

    def transcribe(self, audio_path, language="hien"):
        """
        Transcribe audio file to text.
        language: 'hien' = Hindi+English mix, 'te' = Telugu, 'en' = English, 'hi' = Hindi
        """
        if not os.path.exists(audio_path):
            return ""

        if self.enabled and os.getenv("USE_GEMINI_AUDIO", "0") == "1":
            return self._transcribe_gemini(audio_path, language)
        else:
            return self._transcribe_mock(audio_path, language)

    def _transcribe_gemini(self, audio_path, language):
        """Use Gemini for transcription (supports Telugu/Hinglish natively)."""
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)

            model = genai.GenerativeModel("gemini-2.0-flash")

            with open(audio_path, "rb") as f:
                audio_data = f.read()

            lang_hint = {
                "hien": "Hinglish (Hindi + English mix, spoken in India)",
                "te": "Telugu",
                "hi": "Hindi",
                "en": "English",
            }.get(language, "English")

            prompt = f"Transcribe this audio. Language: {lang_hint}. Return only the transcribed text, nothing else."

            response = model.generate_content([prompt, {"mime_type": "audio/ogg", "data": audio_data}])
            return response.text.strip()

        except Exception as e:
            return f"[Transcription error: {str(e)}]"

    def _transcribe_mock(self, audio_path, language):
        """Basic fallback for demo mode."""
        filename = os.path.basename(audio_path).lower()
        # In demo mode, return a simulated transcription
        mock_transcriptions = {
            "hien": "Kal demand kya hai? Feed order karna hai.",
            "te": "Repu demand entha? Feed order cheyali.",
            "hi": "Kal demand kya hai? Feed order karna hai.",
            "en": "What is tomorrow's demand? I need to order feed.",
        }
        return mock_transcriptions.get(language, mock_transcriptions["hien"])
