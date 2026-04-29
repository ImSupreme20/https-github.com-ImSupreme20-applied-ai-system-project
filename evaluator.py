"""
PawPal+ AI — Test Harness and Evaluation Script.

Runs a set of predefined test cases through the AI agent and prints a
pass/fail summary with confidence scores.  This fulfills the
"Reliability or Testing System" requirement and the stretch-feature
"Test Harness or Evaluation Script."

Usage:
    python evaluator.py
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import List

from ai_agent import AgentResponse, PawPalAgent


# ── Test case definition ───────────────────────────────────────────────────────

@dataclass
class EvalCase:
    name:             str
    pet_info:         dict
    query:            str
    required_keywords: List[str] = field(default_factory=list)  # any one must appear
    should_succeed:   bool = True


# Pre-built evaluation suite
EVAL_CASES: List[EvalCase] = [
    EvalCase(
        name="Dog feeding frequency",
        pet_info={"pet_name": "Buddy", "species": "Dog",
                  "owner_name": "Alex", "tasks": ["Morning walk", "Breakfast"]},
        query="How many times a day should I feed my dog?",
        required_keywords=["feed", "meal", "twice", "once", "daily", "food"],
    ),
    EvalCase(
        name="Cat hydration",
        pet_info={"pet_name": "Luna", "species": "Cat",
                  "owner_name": "Alex", "tasks": ["Feeding", "Litter cleaning"]},
        query="How do I make sure my cat stays hydrated?",
        required_keywords=["water", "hydrat", "drink", "fountain", "wet food"],
    ),
    EvalCase(
        name="Dog exercise needs",
        pet_info={"pet_name": "Max", "species": "Dog",
                  "owner_name": "Jordan", "tasks": ["Morning walk", "Evening walk"]},
        query="How much exercise does my dog need each day?",
        required_keywords=["walk", "exercise", "minute", "hour", "active", "energy"],
    ),
    EvalCase(
        name="Cat grooming advice",
        pet_info={"pet_name": "Whiskers", "species": "Cat",
                  "owner_name": "Sam", "tasks": ["Feeding", "Playtime"]},
        query="How often should I brush my cat?",
        required_keywords=["brush", "groom", "coat", "fur", "hair", "week"],
    ),
    EvalCase(
        name="Vet visit frequency",
        pet_info={"pet_name": "Coco", "species": "Dog",
                  "owner_name": "Riley", "tasks": ["Medication", "Walk"]},
        query="How often should I take my pet to the vet?",
        required_keywords=["vet", "annual", "year", "checkup", "exam", "visit"],
    ),
    EvalCase(
        name="Empty query guardrail",
        pet_info={"pet_name": "Buddy", "species": "Dog",
                  "owner_name": "Alex", "tasks": []},
        query="   ",           # intentionally invalid
        required_keywords=[],
        should_succeed=False,
    ),
    EvalCase(
        name="Missing pet name guardrail",
        pet_info={"pet_name": "", "species": "Dog",
                  "owner_name": "Alex", "tasks": []},
        query="What should I feed my dog?",
        required_keywords=[],
        should_succeed=False,
    ),
]


# ── Evaluation runner ──────────────────────────────────────────────────────────

@dataclass
class EvalResult:
    case:       EvalCase
    response:   AgentResponse
    passed:     bool
    reason:     str
    elapsed_s:  float


def run_evaluation(
    agent: PawPalAgent | None = None,
    cases: List[EvalCase] | None = None,
    verbose: bool = True,
) -> List[EvalResult]:
    """
    Run all eval cases and return results.

    Parameters
    ----------
    agent   : PawPalAgent instance (created automatically if None)
    cases   : list of EvalCase (uses EVAL_CASES if None)
    verbose : print progress while running
    """
    if agent is None:
        agent = PawPalAgent()
    if cases is None:
        cases = EVAL_CASES

    results: List[EvalResult] = []

    for case in cases:
        if verbose:
            print(f"  Running: {case.name} ...", end=" ", flush=True)

        t0 = time.perf_counter()
        try:
            resp = agent.analyze(case.pet_info, case.query)
        except Exception as exc:
            resp = AgentResponse(final_answer="", confidence=0.0, error=str(exc))
        elapsed = time.perf_counter() - t0

        passed, reason = _evaluate(case, resp)
        results.append(EvalResult(case=case, response=resp,
                                  passed=passed, reason=reason,
                                  elapsed_s=elapsed))
        if verbose:
            status = "PASS" if passed else "FAIL"
            conf   = f"confidence={resp.confidence:.2f}" if resp.succeeded else "error"
            print(f"{status}  ({conf}, {elapsed:.1f}s)")

    return results


def _evaluate(case: EvalCase, resp: AgentResponse) -> tuple[bool, str]:
    """Return (passed, reason) for one test case."""
    if not case.should_succeed:
        if not resp.succeeded:
            return True, "Expected failure, got failure (guardrail triggered)"
        return False, f"Expected failure but agent succeeded: {resp.final_answer[:80]}"

    if not resp.succeeded:
        return False, f"Agent returned error: {resp.error}"

    if not case.required_keywords:
        return True, "No keyword check required"

    answer_lower = resp.final_answer.lower()
    found = [kw for kw in case.required_keywords if kw.lower() in answer_lower]
    if found:
        return True, f"Found keyword(s): {found}"
    return False, (
        f"None of the expected keywords found in answer. "
        f"Expected one of: {case.required_keywords}"
    )


def print_summary(results: List[EvalResult]) -> None:
    """Print a formatted evaluation summary."""
    passed = sum(1 for r in results if r.passed)
    total  = len(results)
    avg_conf = (
        sum(r.response.confidence for r in results if r.response.succeeded)
        / max(1, sum(1 for r in results if r.response.succeeded))
    )

    print("\n" + "=" * 60)
    print(f"  EVALUATION SUMMARY: {passed}/{total} passed")
    print(f"  Average confidence (successful runs): {avg_conf:.2f}")
    print("=" * 60)
    for r in results:
        icon = "✅" if r.passed else "❌"
        print(f"  {icon} {r.case.name:<35} ({r.elapsed_s:.1f}s)")
        if not r.passed:
            print(f"     → {r.reason}")
    print("=" * 60)


# ── CLI entry point ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("PawPal+ AI — Evaluation Harness")
    print(f"Running {len(EVAL_CASES)} test cases...\n")
    agent   = PawPalAgent()
    results = run_evaluation(agent, verbose=True)
    print_summary(results)
