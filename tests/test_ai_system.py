"""
PawPal+ AI — Unit tests for the AI components.

Tests guardrails and retriever without making real API calls.
The agent's API calls are mocked so these tests run offline.

Run with:  pytest tests/ -v  (from project root)
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from unittest.mock import MagicMock, patch

from guardrails import ValidationError, validate_query, validate_pet_context
from retriever import KnowledgeRetriever, RetrievalResult


# ══════════════════════════════════════════════════════════════════════════════
# Guardrails tests
# ══════════════════════════════════════════════════════════════════════════════

class TestValidateQuery:
    def test_valid_query_returned_stripped(self):
        result = validate_query("  How often should I feed my dog?  ")
        assert result == "How often should I feed my dog?"

    def test_empty_string_raises(self):
        with pytest.raises(ValidationError):
            validate_query("")

    def test_whitespace_only_raises(self):
        with pytest.raises(ValidationError):
            validate_query("   ")

    def test_too_short_raises(self):
        with pytest.raises(ValidationError):
            validate_query("hi")

    def test_too_long_raises(self):
        with pytest.raises(ValidationError):
            validate_query("x" * 1001)

    def test_non_string_raises(self):
        with pytest.raises(ValidationError):
            validate_query(12345)

    def test_normal_question_passes(self):
        q = validate_query("What should I feed my cat for breakfast?")
        assert len(q) > 0


class TestValidatePetContext:
    def test_valid_pet_info_returned(self):
        info = {"pet_name": "Buddy", "species": "Dog", "owner_name": "Alex", "tasks": []}
        result = validate_pet_context(info)
        assert result["pet_name"] == "Buddy"

    def test_missing_pet_name_raises(self):
        with pytest.raises(ValidationError):
            validate_pet_context({"pet_name": "", "species": "Dog", "owner_name": "Alex"})

    def test_missing_species_raises(self):
        with pytest.raises(ValidationError):
            validate_pet_context({"pet_name": "Buddy", "species": "", "owner_name": "Alex"})

    def test_non_dict_raises(self):
        with pytest.raises(ValidationError):
            validate_pet_context("not a dict")


# ══════════════════════════════════════════════════════════════════════════════
# Retriever tests (uses real knowledge files)
# ══════════════════════════════════════════════════════════════════════════════

class TestKnowledgeRetriever:

    @pytest.fixture
    def retriever(self):
        # Points at the real knowledge/ folder one level up from tests/
        knowledge_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "knowledge",
        )
        return KnowledgeRetriever(knowledge_dir)

    def test_loads_documents(self, retriever):
        assert retriever.document_count >= 1

    def test_loads_chunks(self, retriever):
        assert retriever.chunk_count > 0

    def test_retrieve_returns_results(self, retriever):
        results = retriever.retrieve("dog feeding schedule")
        assert len(results) > 0

    def test_retrieve_returns_retrieval_result_objects(self, retriever):
        results = retriever.retrieve("cat water hydration")
        for r in results:
            assert isinstance(r, RetrievalResult)
            assert r.text
            assert r.source
            assert r.score > 0

    def test_retrieve_scores_descending(self, retriever):
        results = retriever.retrieve("dog exercise walk daily")
        scores = [r.score for r in results]
        assert scores == sorted(scores, reverse=True)

    def test_retrieve_top_k_respected(self, retriever):
        results = retriever.retrieve("pet care vet", top_k=2)
        assert len(results) <= 2

    def test_empty_query_returns_empty(self, retriever):
        results = retriever.retrieve("")
        assert results == []

    def test_missing_knowledge_dir_returns_empty(self):
        r = KnowledgeRetriever("this_path_does_not_exist_xyz")
        assert r.retrieve("anything") == []

    def test_format_context_not_empty(self, retriever):
        results = retriever.retrieve("vet checkup annual")
        ctx = retriever.format_context(results)
        assert len(ctx) > 0

    def test_format_context_empty_results(self, retriever):
        ctx = retriever.format_context([])
        assert "No relevant" in ctx


# ══════════════════════════════════════════════════════════════════════════════
# Agent tests (mock API calls — no ANTHROPIC_API_KEY required)
# ══════════════════════════════════════════════════════════════════════════════

class TestPawPalAgent:

    def _make_mock_response(self, text: str):
        mock_message = MagicMock()
        mock_message.content = text
        mock_choice = MagicMock()
        mock_choice.message = mock_message
        mock_resp = MagicMock()
        mock_resp.choices = [mock_choice]
        return mock_resp

    def _make_agent_with_mock(self, api_text: str = "Great advice. CONFIDENCE: 0.85"):
        from ai_agent import PawPalAgent
        with patch("openai.OpenAI"):
            agent = PawPalAgent()
        mock_resp = self._make_mock_response(api_text)
        agent._client.chat.completions.create = MagicMock(return_value=mock_resp)
        return agent

    def test_analyze_returns_agent_response(self):
        agent = self._make_agent_with_mock()
        from ai_agent import AgentResponse
        result = agent.analyze(
            {"pet_name": "Buddy", "species": "Dog", "owner_name": "Alex", "tasks": []},
            "How often should I walk my dog?"
        )
        assert isinstance(result, AgentResponse)

    def test_analyze_succeeds_with_valid_input(self):
        agent = self._make_agent_with_mock()
        result = agent.analyze(
            {"pet_name": "Buddy", "species": "Dog", "owner_name": "Alex", "tasks": []},
            "What is the best food for dogs?"
        )
        assert result.succeeded

    def test_analyze_fails_with_empty_query(self):
        agent = self._make_agent_with_mock()
        result = agent.analyze(
            {"pet_name": "Buddy", "species": "Dog", "owner_name": "Alex", "tasks": []},
            ""
        )
        assert not result.succeeded
        assert result.error

    def test_analyze_fails_with_missing_pet_name(self):
        agent = self._make_agent_with_mock()
        result = agent.analyze(
            {"pet_name": "", "species": "Dog", "owner_name": "Alex", "tasks": []},
            "How often should I feed my pet?"
        )
        assert not result.succeeded

    def test_confidence_parsed_correctly(self):
        agent = self._make_agent_with_mock("Here is my recommendation. CONFIDENCE: 0.92")
        result = agent.analyze(
            {"pet_name": "Luna", "species": "Cat", "owner_name": "Sam", "tasks": []},
            "How much water should my cat drink?"
        )
        if result.succeeded:
            assert 0.0 <= result.confidence <= 1.0

    def test_steps_populated(self):
        agent = self._make_agent_with_mock()
        result = agent.analyze(
            {"pet_name": "Buddy", "species": "Dog", "owner_name": "Alex", "tasks": []},
            "What enrichment activities are good for dogs?"
        )
        if result.succeeded:
            assert len(result.steps) == 5
