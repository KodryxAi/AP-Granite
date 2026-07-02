#!/usr/bin/env python3
"""
TEXT-TO-SPEECH MODULE — Converts responses to voice in Telugu, Hindi, Hinglish.
For Kadapa poultry farmers who prefer listening over reading.
"""

import os, tempfile
from pathlib import Path


class TextToSpeech:
    """
    Converts text to speech in Indian languages.
    Supports: Telugu, Hindi, Hinglish, English
    """

    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY", "")  # For Gemini TTS
        self.enabled = bool(self.api_key)

    def synthesize(self, text, language="hien", output_path=None):
        """
        Synthesize text to speech.
        Returns path to audio file.
        """
        if output_path is None:
            temp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
            output_path = temp.name
            temp.close()

        if self.enabled and os.getenv("USE_GEMINI_AUDIO", "0") == "1":
            return self._synthesize_gemini(text, language, output_path)
        else:
            return self._synthesize_mock(text, language, output_path)

    def _synthesize_gemini(self, text, language, output_path):
        """Use Gemini or gTTS for voice synthesis."""
        try:
            from gtts import gTTS
            tts_lang = {"hien": "hi", "te": "te", "hi": "hi", "en": "en"}.get(language, "hi")
            tts = gTTS(text=text, lang=tts_lang, slow=False)
            tts.save(output_path)
            return output_path
        except ImportError:
            return self._synthesize_mock(text, language, output_path)
        except Exception as e:
            print(f"TTS error: {e}")
            return output_path

    def _synthesize_mock(self, text, language, output_path):
        """Create a silent placeholder audio file (demo mode)."""
        import wave, struct
        # Create a minimal WAV file with silence
        duration = min(10, max(2, len(text) // 10))  # ~10 chars per second
        sample_rate = 8000
        n_samples = sample_rate * duration

        with wave.open(output_path, "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(b"\x00" * n_samples * 2)

        return output_path
