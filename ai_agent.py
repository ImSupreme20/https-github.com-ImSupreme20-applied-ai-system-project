"""
PawPal+ AI — Agentic Pet Care Assistant.

Implements a five-step agentic workflow:
  1. Plan   — identify what information is needed
  2. Retrieve — RAG lookup of the knowledge base
  3. Draft  — generate an initial recommendation
  4. Critique — self-review for gaps or errors
  5. Finalize — produce the final answer with a confidence score

Each step is logged and returned in AgentResponse so the UI can show
observable intermediate reasoning.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List

import openai
from dotenv import load_dotenv

load_dotenv()

from guardrails import (
    ValidationError,
    log_interaction,
    log_step,
    validate_pet_context,
    validate_query,
)
from retriever import KnowledgeRetriever, RetrievalResult

MODEL = "llama-3.3-70b-versatile"
MAX_TOKENS = 1024


# ── Response dataclass ─────────────────────────────────────────────────────────

@dataclass
class AgentResponse:
    final_answer:   str
    confidence:     float                        # 0.0 – 1.0
    steps:          Dict[str, str] = field(default_factory=dict)
    sources:        List[RetrievalResult] = field(default_factory=list)
    error:          str = ""

    @property
    def succeeded(self) -> bool:
        return not self.error


# ── Agent ──────────────────────────────────────────────────────────────────────

class PawPalAgent:
    """
    Multi-step AI agent for pet care advice.

    Uses RAG to ground responses in the knowledge base, then performs
    a self-critique loop before returning a confidence-scored answer.
    """

    def __init__(self, knowledge_dir: str = "knowledge"):
        self._client = openai.OpenAI(
            base_url="https://api.groq.com/openai/v1",
            api_key=os.getenv("GROQ_API_KEY"),
        )
        self._retriever = KnowledgeRetriever(knowledge_dir)

    # ── Public entry point ─────────────────────────────────────────────────────

    def analyze(self, pet_info: dict, query: str) -> AgentResponse:
        """
        Run the full five-step agentic workflow.

        Parameters
        ----------
        pet_info : dict  — keys: pet_name, species, owner_name, tasks (list of str)
        query    : str   — the user's pet-care question

        Returns
        -------
        AgentResponse with final answer, confidence score, and step traces.
        """
        steps: Dict[str, str] = {}

        try:
            query    = validate_query(query)
            pet_info = validate_pet_context(pet_info)
        except ValidationError as exc:
            return AgentResponse(
                final_answer="",
                confidence=0.0,
                error=str(exc),
            )

        pet_ctx = self._format_pet_context(pet_info)

        # ── Step 1: Plan ───────────────────────────────────────────────────────
        log_step("plan", query[:60])
        plan_text = self._call(
            system="You are a veterinary care planning assistant.",
            user=(
                f"A pet owner has asked:\n\"{query}\"\n\n"
                f"Pet context:\n{pet_ctx}\n\n"
                "In 2-3 sentences, identify: what specific information would "
                "best answer this question and what risks or nuances to watch for."
            ),
        )
        steps["1_plan"] = plan_text

        # ── Step 2: Retrieve (RAG) ────────────────────────────────────────────
        log_step("retrieve")
        rag_query = f"{pet_info.get('species', '')} {query}"
        results   = self._retriever.retrieve(rag_query, top_k=4)
        context   = self._retriever.format_context(results)
        steps["2_retrieve"] = (
            f"Retrieved {len(results)} chunk(s) from {self._retriever.document_count} "
            f"knowledge document(s).\n\nContext:\n{context[:600]}..."
            if len(context) > 600 else
            f"Retrieved {len(results)} chunk(s).\n\nContext:\n{context}"
        )

        # ── Step 3: Draft ──────────────────────────────────────────────────────
        log_step("draft")
        draft_text = self._call(
            system=(
                "You are an expert pet care advisor. "
                "Use the provided background knowledge to give practical, safe advice."
            ),
            user=(
                f"Question: \"{query}\"\n\n"
                f"Pet context:\n{pet_ctx}\n\n"
                f"Background knowledge:\n{context}\n\n"
                f"Planning notes:\n{plan_text}\n\n"
                "Write a clear, practical recommendation (3-5 sentences)."
            ),
        )
        steps["3_draft"] = draft_text

        # ── Step 4: Critique ───────────────────────────────────────────────────
        log_step("critique")
        critique_text = self._call(
            system="You are a critical reviewer of pet care advice.",
            user=(
                f"Review this pet care recommendation for accuracy and safety:\n\n"
                f"\"{draft_text}\"\n\n"
                "List any important gaps, safety concerns, or corrections "
                "in 2-3 bullet points. If the advice is solid, say so briefly."
            ),
        )
        steps["4_critique"] = critique_text

        # ── Step 5: Finalize ───────────────────────────────────────────────────
        log_step("finalize")
        final_text = self._call(
            system="You are a trusted pet care assistant providing final, polished advice.",
            user=(
                f"Original question: \"{query}\"\n\n"
                f"Pet: {pet_info.get('pet_name')} ({pet_info.get('species')})\n\n"
                f"Draft recommendation:\n{draft_text}\n\n"
                f"Critique notes:\n{critique_text}\n\n"
                "Provide a final, improved response that addresses the critique. "
                "End your response with exactly this line:\n"
                "CONFIDENCE: <number between 0.0 and 1.0>"
            ),
        )

        confidence = self._parse_confidence(final_text)
        final_answer = self._strip_confidence_line(final_text)
        steps["5_finalize"] = final_text

        log_interaction(
            query=query,
            response=final_answer,
            confidence=confidence,
            steps_taken=5,
        )

        return AgentResponse(
            final_answer=final_answer,
            confidence=confidence,
            steps=steps,
            sources=results,
        )

    # ── Private helpers ────────────────────────────────────────────────────────

    def _call(self, system: str, user: str) -> str:
        """Single synchronous Gemini API call with graceful error handling."""
        try:
            response = self._client.chat.completions.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            return response.choices[0].message.content.strip()
        except Exception as exc:
            return f"[API error: {exc}]"

    @staticmethod
    def _format_pet_context(pet_info: dict) -> str:
        tasks = pet_info.get("tasks", [])
        task_str = (
            "\n".join(f"  • {t}" for t in tasks[:8])
            if tasks else "  (no tasks listed)"
        )
        return (
            f"Owner: {pet_info.get('owner_name', 'Unknown')}\n"
            f"Pet name: {pet_info.get('pet_name')}\n"
            f"Species: {pet_info.get('species')}\n"
            f"Today's tasks:\n{task_str}"
        )

    @staticmethod
    def _parse_confidence(text: str) -> float:
        import re
        match = re.search(r"CONFIDENCE:\s*([0-9]*\.?[0-9]+)", text)
        if match:
            try:
                return min(max(float(match.group(1)), 0.0), 1.0)
            except ValueError:
                pass
        return 0.7   # default if parsing fails

    @staticmethod
    def _strip_confidence_line(text: str) -> str:
        import re
        return re.sub(r"\nCONFIDENCE:.*$", "", text, flags=re.MULTILINE).strip()
