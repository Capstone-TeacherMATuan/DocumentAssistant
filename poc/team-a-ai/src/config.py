"""Shared configuration for Team A AI PoCs."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

TEAM_A_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(TEAM_A_ROOT / ".env", override=False)


@dataclass(frozen=True)
class Settings:
    pg_host: str = os.getenv("POSTGRES_HOST", "127.0.0.1")
    pg_port: int = int(os.getenv("POSTGRES_PORT", "5434"))
    pg_db: str = os.getenv("POSTGRES_DB", "docassistant_a")
    pg_user: str = os.getenv("POSTGRES_USER", "team_a")
    pg_password: str = os.getenv("POSTGRES_PASSWORD", "team_a_local_dev")

    embedding_model: str = os.getenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-small")
    embedding_dim: int = int(os.getenv("EMBEDDING_DIM", "384"))

    llm_provider: str = os.getenv("LLM_PROVIDER", "gemini")
    llm_model: str = os.getenv("LLM_MODEL", os.getenv("LLM_MODEL_ID", "gemini-2.0-flash")).strip()
    llm_api_key: str = os.getenv("LLM_API_KEY", "").strip()
    llm_price_input_per_1m: float = float(os.getenv("LLM_PRICE_INPUT_PER_1M", "0.30"))
    llm_price_output_per_1m: float = float(os.getenv("LLM_PRICE_OUTPUT_PER_1M", "2.50"))

    evidence_base_dir: Path = TEAM_A_ROOT / os.getenv("EVIDENCE_BASE_DIR", "experiments")
    tesseract_cmd: str = os.getenv("TESSERACT_CMD", "").strip()

    @property
    def dsn(self) -> str:
        return (
            f"host={self.pg_host} port={self.pg_port} dbname={self.pg_db} "
            f"user={self.pg_user} password={self.pg_password}"
        )


def get_settings() -> Settings:
    return Settings()


def estimate_cost_usd(
    input_tokens: int,
    output_tokens: int,
    settings: Settings | None = None,
) -> float:
    """Estimate USD cost for an LLM call using configured per-1M token rates."""
    cfg = settings or get_settings()
    in_cost = (input_tokens / 1_000_000) * cfg.llm_price_input_per_1m
    out_cost = (output_tokens / 1_000_000) * cfg.llm_price_output_per_1m
    return round(in_cost + out_cost, 6)
