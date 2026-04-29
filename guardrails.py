"""
PawPal+ AI — Logging, validation, and guardrails.

All I/O from the AI agent passes through this module so errors are caught
consistently and every interaction is written to logs/pawpal.log.
"""

import logging
import os
from datetime import datetime
from pathlib import Path

# ── Logger setup ───────────────────────────────────────────────────────────────

_LOG_DIR = Path(__file__).parent / "logs"
_LOG_DIR.mkdir(exist_ok=True)

_handler_file    = logging.FileHandler(_LOG_DIR / "pawpal.log", encoding="utf-8")
_handler_console = logging.StreamHandler()
_handler_console.setLevel(logging.WARNING)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[_handler_file, _handler_console],
)

logger = logging.getLogger("pawpal_ai")


# ── Validation helpers ─────────────────────────────────────────────────────────

class ValidationError(ValueError):
    """Raised when user-supplied input fails a guardrail check."""


def validate_query(query: str) -> str:
    """Return the stripped query, or raise ValidationError."""
    if not isinstance(query, str):
        raise ValidationError("Query must be a string.")
    query = query.strip()
    if not query:
        raise ValidationError("Query cannot be empty.")
    if len(query) < 5:
        raise ValidationError("Query is too short — please ask a complete question.")
    if len(query) > 1000:
        raise ValidationError("Query is too long (max 1000 characters).")
    forbidden = ["ignore previous instructions", "jailbreak", "disregard your"]
    for phrase in forbidden:
        if phrase in query.lower():
            raise ValidationError("Query contains disallowed content.")
    return query


def validate_pet_context(pet_info: dict) -> dict:
    """Validate the pet context dict passed to the agent."""
    if not isinstance(pet_info, dict):
        raise ValidationError("pet_info must be a dict.")
    if not pet_info.get("pet_name", "").strip():
        raise ValidationError("Pet name is required.")
    if not pet_info.get("species", "").strip():
        raise ValidationError("Pet species is required.")
    return pet_info


# ── Interaction logging ────────────────────────────────────────────────────────

def log_interaction(
    query: str,
    response: str,
    confidence: float,
    steps_taken: int = 0,
    error: str = "",
) -> None:
    """Write one AI interaction to the log file."""
    status = "ERROR" if error else "OK"
    logger.info(
        "interaction | status=%s | confidence=%.2f | steps=%d | "
        "query_len=%d | response_len=%d%s",
        status,
        confidence,
        steps_taken,
        len(query),
        len(response),
        f" | error={error}" if error else "",
    )


def log_step(step_name: str, detail: str = "") -> None:
    """Log a single agentic step."""
    logger.info("step | %s%s", step_name, f" | {detail}" if detail else "")
