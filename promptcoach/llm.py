"""Thin wrapper around the Gemini API with JSON output and retry on rate limits."""
import json
import os
import re
import time

from google import genai
from google.genai import types

DEFAULT_MODEL = os.getenv("PROMPTCOACH_MODEL", "gemini-3.5-flash-lite")


class LLM:
    def __init__(self, api_key: str | None = None, model: str = DEFAULT_MODEL, min_interval: float = 4.5):
        key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not key:
            raise ValueError("Set GEMINI_API_KEY (free key: https://aistudio.google.com/apikey)")
        self.client = genai.Client(api_key=key)
        self.model = model
        self.min_interval = min_interval  # seconds between calls (free tier ~15 requests/min)
        self._last = 0.0
        self.calls = 0

    def _wait(self):
        dt = time.time() - self._last
        if dt < self.min_interval:
            time.sleep(self.min_interval - dt)
        self._last = time.time()

    def generate(self, prompt: str, system: str | None = None, temperature: float = 0.7,
                 json_mode: bool = False, retries: int = 12) -> str:
        config = types.GenerateContentConfig(
            system_instruction=system,
            temperature=temperature,
            response_mime_type="application/json" if json_mode else None,
        )
        delay = 10
        for attempt in range(retries):
            self._wait()
            try:
                resp = self.client.models.generate_content(model=self.model, contents=prompt, config=config)
                self.calls += 1
                return (resp.text or "").strip()
            except Exception as e:  # rate limit / transient errors
                msg = str(e)
                code = getattr(e, "code", None) or getattr(e, "status_code", None)
                if attempt == retries - 1 or (isinstance(code, int) and code < 500 and code != 429):
                    raise
                print(f"      (API busy: {msg[:120]} ... retrying)", flush=True)
                m = re.search(r"retry in ([\d.]+)s", msg)
                time.sleep(float(m.group(1)) + 1 if m else delay)
                delay = min(delay * 2, 60)
        return ""

    def generate_json(self, prompt: str, system: str | None = None, temperature: float = 0.2) -> dict:
        text = self.generate(prompt, system=system, temperature=temperature, json_mode=True)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            m = re.search(r"\{.*\}", text, re.S)
            return json.loads(m.group(0)) if m else {}
