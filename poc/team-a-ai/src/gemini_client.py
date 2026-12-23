"""Gemini multimodal benchmark client with latency, token, and cost tracking."""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import Any

from google import genai
from google.genai import types

from src.config import Settings, estimate_cost_usd, get_settings


@dataclass
class LLMCallResult:
    text: str
    model_id: str
    latency_s: float
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost_usd: float
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class GeminiBenchClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        api_key = self.settings.llm_api_key.strip()
        if not api_key or api_key == "your_llm_api_key_here":
            raise ValueError(
                "Missing LLM_API_KEY in poc/team-a-ai/.env. "
                "Copy poc/team-a-ai/.env.example to .env and provide a valid key."
            )
        self.client = genai.Client(api_key=api_key)

    def generate(
        self,
        contents: Any,
        system_instruction: str | None = None,
        response_schema: Any | None = None,
        temperature: float = 0.0,
    ) -> LLMCallResult:
        """Call Gemini API and record latency, token usage, and estimated USD cost."""
        config_kwargs: dict[str, Any] = {"temperature": temperature}
        if system_instruction:
            config_kwargs["system_instruction"] = system_instruction
        if response_schema is not None:
            config_kwargs["response_mime_type"] = "application/json"
            config_kwargs["response_schema"] = response_schema

        config = types.GenerateContentConfig(**config_kwargs)

        start = time.perf_counter()
        try:
            response = self.client.models.generate_content(
                model=self.settings.llm_model,
                contents=contents,
                config=config,
            )
            elapsed = time.perf_counter() - start

            usage = getattr(response, "usage_metadata", None)
            in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
            out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
            tot_tok = int(getattr(usage, "total_token_count", in_tok + out_tok) or 0)
            cost = estimate_cost_usd(in_tok, out_tok, self.settings)

            return LLMCallResult(
                text=response.text or "",
                model_id=self.settings.llm_model,
                latency_s=round(elapsed, 4),
                input_tokens=in_tok,
                output_tokens=out_tok,
                total_tokens=tot_tok,
                cost_usd=cost,
            )
        except Exception as exc:
            elapsed = time.perf_counter() - start
            return LLMCallResult(
                text="",
                model_id=self.settings.llm_model,
                latency_s=round(elapsed, 4),
                input_tokens=0,
                output_tokens=0,
                total_tokens=0,
                cost_usd=0.0,
                error=f"{type(exc).__name__}: {exc}",
            )
