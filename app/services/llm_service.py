import logging
from typing import Any, Dict, List, Optional
from openai import OpenAI

from app.core.config import settings

logger = logging.getLogger(__name__)


class LLMService:
    """Configurable Groq / OpenAI-compatible LLM wrapper with graceful fallback."""

    def __init__(self):
        self.api_key = settings.GROQ_API_KEY
        self.model = settings.GROQ_MODEL
        self.base_url = settings.GROQ_BASE_URL
        self._client: Optional[OpenAI] = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key != "your_groq_api_key_here")

    def _get_client(self) -> Optional[OpenAI]:
        if not self.is_configured:
            return None
        if self._client is None:
            self._client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=30.0,
            )
        return self._client

    def chat(
        self,
        messages: List[Dict[str, Any]],
        temperature: float = 0.4,
        max_tokens: int = 800,
        model_override: Optional[str] = None,
    ) -> Dict[str, Any]:
        client = self._get_client()
        if not client:
            return {
                "ok": False,
                "content": None,
                "model": model_override or self.model,
                "error": "GROQ_API_KEY is not configured.",
            }
        try:
            resp = client.chat.completions.create(
                model=model_override or self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            text = resp.choices[0].message.content or ""
            return {
                "ok": True,
                "content": text.strip(),
                "model": resp.model or (model_override or self.model),
                "error": None,
            }
        except Exception as exc:
            logger.warning("LLM request failed: %s", exc)
            return {
                "ok": False,
                "content": None,
                "model": model_override or self.model,
                "error": str(exc),
            }


llm_service = LLMService()
