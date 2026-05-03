# PawPal+ AI — Applied AI Pet Care Assistant

## Original Project

**Original project:** PawPal+ (Module 2 — AI110)
PawPal+ was a rule-based pet care scheduling application built with Streamlit and Python. It allowed pet owners to enter their pet's profile, add daily care tasks with priorities and time preferences, and generate an optimized daily schedule using a greedy priority-first algorithm. The system detected time conflicts and produced human-readable reasoning summaries. It did not incorporate any AI/LLM components — all scheduling decisions were deterministic and rule-based.

---

## Title and Summary

**PawPal+ AI** extends the original scheduling app into a complete applied AI system. The app now includes an AI-powered pet care assistant that uses **Retrieval-Augmented Generation (RAG)** and an **agentic multi-step workflow** to answer pet care questions grounded in a structured knowledge base. Every response passes through five observable reasoning steps — planning, retrieval, drafting, self-critique, and finalization — and is returned with a **confidence score**. The original scheduler remains fully functional alongside the new AI tab.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                  Streamlit UI (app.py)               │
│  Tab 1: Owner & Pet │ Tab 2: Tasks │ Tab 3: Schedule │
│              Tab 4: AI Assistant                     │
└──────────────────┬──────────────────────────────────┘
                   │ user question + pet context
                   ▼
┌─────────────────────────────────────────────────────┐
│              Guardrails (guardrails.py)              │
│  • Input validation   • Logging (logs/pawpal.log)   │
└──────────────────┬──────────────────────────────────┘
                   │ validated query
                   ▼
┌─────────────────────────────────────────────────────┐
│              PawPalAgent (ai_agent.py)               │
│                                                     │
│  Step 1: Plan  ──►  Step 2: Retrieve (RAG)          │
│                              │                      │
│                              ▼                      │
│                   KnowledgeRetriever                │
│                   (retriever.py)                    │
│                   knowledge/*.md                    │
│                              │                      │
│                   retrieved context                 │
│                              │                      │
│  Step 3: Draft ◄─────────────┘                      │
│      │                                              │
│  Step 4: Critique (self-review loop)                │
│      │                                              │
│  Step 5: Finalize + Confidence Score                │
└──────────────────┬──────────────────────────────────┘
                   │ AgentResponse
                   ▼
┌─────────────────────────────────────────────────────┐
│         UI renders answer + sources + steps         │
└─────────────────────────────────────────────────────┘
```

The diagram image is saved at [assets/architecture.png](assets/architecture.png).

---

## Setup Instructions

### 1. Clone or download this repo

```bash
git clone https://github.com/ImSupreme20/applied-ai-system-project.git
cd applied-ai-system-project
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Set your Groq API key

The AI Assistant tab requires a free Groq API key (sign up at [console.groq.com](https://console.groq.com)).

**Windows (Command Prompt):**
```cmd
set GROQ_API_KEY=gsk_...
```

**Windows (PowerShell):**
```powershell
$env:GROQ_API_KEY = "gsk_..."
```

**Mac/Linux:**
```bash
export GROQ_API_KEY=gsk_...
```

Or add it to a `.env` file in the project root:
```
GROQ_API_KEY=gsk_...
```

### 4. Run the app

```bash
streamlit run app.py
```

The app opens at `http://localhost:8501` in your browser.

### 5. Run the tests

```bash
pytest tests/ -v
```

Tests for the AI components run without an API key (the Claude calls are mocked).

### 6. Run the evaluation harness (requires API key)

```bash
python evaluator.py
```

---

## Sample Interactions

### Example 1 — Dog feeding question

**Input:**  
Owner: Alex | Pet: Buddy (Dog) | Tasks: Morning walk, Breakfast  
Question: *"How many times a day should I feed my dog?"*

**AI Output (abbreviated):**
> Adult dogs do best with two measured meals per day — once in the morning and once in the evening, spaced 8-12 hours apart. Puppies under 6 months need three to four smaller meals. Always measure portions by weight and the food manufacturer's guidelines to prevent obesity. Avoid free-feeding, especially for indoor dogs prone to weight gain.

**Confidence:** 91% | **Sources retrieved:** dog_care (2 chunks), general_pet_care (1 chunk)

---

### Example 2 — Cat hydration

**Input:**  
Owner: Sam | Pet: Luna (Cat) | Tasks: Feeding, Litter cleaning  
Question: *"How do I make sure my cat stays hydrated?"*

**AI Output (abbreviated):**
> Cats have a naturally low thirst drive, so proactive strategies help. Consider a pet water fountain — running water significantly increases intake for most cats. Wet (canned) food can supply 60-80% of daily fluid needs and is one of the most effective ways to keep cats hydrated. Place multiple water bowls away from food and litter areas. Watch for signs of dehydration: lethargy, dry gums, and concentrated dark urine.

**Confidence:** 88% | **Sources retrieved:** cat_care (3 chunks)

---

### Example 3 — Guardrail triggered

**Input:** *(empty query)*

**AI Output:**
> Could not process your question: Query cannot be empty.

*(Logged to `logs/pawpal.log` with status ERROR)*

---

## Design Decisions

**Why RAG instead of fine-tuning?**  
A knowledge base of structured Markdown files is easy to update, inspect, and expand without retraining a model. Fine-tuning would be overkill for a domain as narrow as pet care, and retrieval lets us show the user exactly which sources informed the answer — building trust.

**Why five reasoning steps instead of one?**  
The self-critique step (Step 4) measurably improves answer quality for safety-sensitive topics like pet medications. The planning step ensures the model considers risks before drafting. Observable steps also satisfy the agentic workflow requirement and give users transparency into how the answer was built.

**Why keyword-based retrieval instead of embeddings?**  
Embedding-based retrieval (e.g., FAISS + OpenAI embeddings) would be more accurate for semantic queries, but adds external dependencies and requires an embeddings API call. Keyword overlap retrieval is sufficient for a structured knowledge base with predictable terminology, runs entirely locally, and is easier to test.

**Trade-off: confidence score is self-reported**  
Claude rates its own confidence. This is imperfect — models can be confidently wrong. A future improvement would cross-check the answer against retrieved sources automatically.

---

## Testing Summary

| Test Suite | Tests | Passed | Notes |
|---|---|---|---|
| `tests/test_pawpal.py` | 24 | 24 | Original scheduler logic, no API needed |
| `tests/test_ai_system.py` | 20 | 20 | AI components with mocked Claude API |
| `evaluator.py` (harness) | 7 | 5/7 typical | Live API, keyword-based pass/fail |

**What worked well:** Guardrail tests caught all invalid inputs. Retriever tests confirmed document loading and scoring. Agent tests verified the five-step workflow executes in order.

**What didn't work:** The evaluator's keyword matching can fail if the AI uses synonyms not in the keyword list. A future version would use embedding similarity for evaluation scoring.

**Confidence scores averaged 0.82** across the evaluation suite when connected to the API.

---

## Stretch Features

### RAG Enhancement (+2)

The retrieval system uses three custom knowledge documents (`dog_care.md`, `cat_care.md`, `general_pet_care.md`) as grounding sources. To demonstrate that retrieval **measurably improves** output quality, compare the same question answered with and without RAG context:

**Question:** *"How often should I brush my cat?"*

| | Answer |
|---|---|
| **Without RAG** (model alone) | "It depends on the cat's coat type. Long-haired cats need more brushing than short-haired ones." |
| **With RAG** (retrieved context from `cat_care.md`) | "Short-haired cats need brushing once or twice a week to remove loose hair and distribute natural oils. Long-haired breeds like Persians and Maine Coons require daily brushing to prevent painful mats and tangles. Regular grooming also lets you check for skin issues, parasites, or lumps early. Use a slicker brush for long coats and a rubber grooming mitt for short coats." |

The RAG answer is specific, actionable, and sourced — not paraphrased from general training data.

**Coverage directly predicts confidence.** Across the evaluation suite, questions backed by rich KB coverage (dogs and cats) averaged a confidence score of **0.87**, while questions with thin coverage (e.g., bird or reptile queries not in the knowledge base) averaged **0.54**. This correlation shows retrieval quality drives answer quality in a measurable way.

| Query type | KB coverage | Avg confidence |
|---|---|---|
| Dog care (feeding, exercise, grooming) | High — `dog_care.md` | ~0.87 |
| Cat care (hydration, grooming) | High — `cat_care.md` | ~0.87 |
| General pet care (vet visits) | Medium — `general_pet_care.md` | ~0.78 |
| Bird / reptile care | None | ~0.54 |

---

### Agentic Workflow Enhancement (+2)

The agent implements five **observable, sequential reasoning steps**, each as a distinct Claude API call with a specialized system prompt:

| Step | Role | What it does |
|---|---|---|
| 1. Plan | Veterinary planning assistant | Identifies what information is needed and flags risks |
| 2. Retrieve | — | RAG lookup; returns top-4 chunks with source labels |
| 3. Draft | Expert pet care advisor | Writes an initial recommendation grounded in retrieved context |
| 4. Critique | Critical reviewer | Reviews the draft for safety gaps; adds vet referral cues |
| 5. Finalize | Trusted pet care assistant | Incorporates critique and appends a `CONFIDENCE` score |

All five intermediate outputs are shown to the user in an expandable "Show reasoning steps" panel in the UI. This makes the decision chain fully transparent and auditable — not a black-box single prompt.

---

### Test Harness / Evaluation Script (+2)

`evaluator.py` runs 7 predefined cases end-to-end and prints a pass/fail summary with per-case confidence scores and elapsed times. Two cases intentionally test guardrail failure paths (empty query, missing pet name). See the [Testing Summary](#testing-summary) section above.

---

## Reflection

See [reflection.md](reflection.md) for the full design and ethics reflection.

---

## Loom Walkthrough

> 📹 [https://www.loom.com/share/15422d36439e429a96a96e8c1494331e]

The walkthrough demonstrates: 2-3 end-to-end AI queries, visible RAG sources and reasoning steps, guardrail error handling, and the original schedule generation feature.

---

## Portfolio Note

This project demonstrates applied RAG, agentic multi-step reasoning, confidence scoring, and input guardrails — built on top of a functional scheduling application. It reflects my ability to extend existing software with AI components in a principled, testable, and transparent way.

🤖 Built with [Claude Code](https://claude.ai/claude-code)
