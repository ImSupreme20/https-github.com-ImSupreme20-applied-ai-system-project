"""
PawPal+ AI — RAG Knowledge Retriever.

Loads plain-text / Markdown documents from the knowledge/ directory and
answers keyword queries by returning the most relevant paragraphs.  No
external vector database is required; relevance is scored by token-overlap
(a simplified TF-IDF-style approach).
"""

import re
from pathlib import Path
from typing import List, Tuple


class RetrievalResult:
    def __init__(self, text: str, source: str, score: float):
        self.text   = text
        self.source = source
        self.score  = score

    def __repr__(self) -> str:
        return f"RetrievalResult(source={self.source!r}, score={self.score:.2f})"


class KnowledgeRetriever:
    """
    Loads Markdown documents from `knowledge_dir` and supports keyword-based
    retrieval to provide grounding context for the AI agent.
    """

    def __init__(self, knowledge_dir: str = "knowledge"):
        self.knowledge_dir = Path(knowledge_dir)
        self._chunks: List[Tuple[str, str]] = []   # (text, source_filename)
        self._load()

    # ── Loading ────────────────────────────────────────────────────────────────

    def _load(self) -> None:
        """Read all .md and .txt files, split into paragraph chunks."""
        if not self.knowledge_dir.exists():
            return
        for path in sorted(self.knowledge_dir.glob("*.md")):
            self._ingest(path)
        for path in sorted(self.knowledge_dir.glob("*.txt")):
            self._ingest(path)

    def _ingest(self, path: Path) -> None:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return
        # Split on blank lines to get logical paragraphs
        paragraphs = re.split(r"\n{2,}", text)
        for para in paragraphs:
            para = para.strip()
            # Skip headings-only or very short chunks
            if len(para) > 40 and not para.startswith("#"):
                self._chunks.append((para, path.stem))

    # ── Retrieval ──────────────────────────────────────────────────────────────

    def retrieve(self, query: str, top_k: int = 4) -> List[RetrievalResult]:
        """
        Return the top_k most relevant chunks for `query`.

        Scoring: for each query token, count how many times it appears in
        the chunk (case-insensitive).  Final score is normalised by chunk
        length to avoid rewarding verbosity.
        """
        if not self._chunks:
            return []

        query_tokens = set(re.findall(r"\w+", query.lower()))
        if not query_tokens:
            return []

        scored: List[RetrievalResult] = []
        for text, source in self._chunks:
            chunk_tokens = re.findall(r"\w+", text.lower())
            if not chunk_tokens:
                continue
            hits = sum(1 for tok in chunk_tokens if tok in query_tokens)
            score = hits / (len(chunk_tokens) ** 0.5)   # length normalisation
            if score > 0:
                scored.append(RetrievalResult(text=text, source=source, score=score))

        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:top_k]

    def format_context(self, results: List[RetrievalResult]) -> str:
        """Return retrieved chunks formatted as a context block for the LLM."""
        if not results:
            return "No relevant background information found."
        parts = []
        for r in results:
            parts.append(f"[Source: {r.source}]\n{r.text}")
        return "\n\n---\n\n".join(parts)

    @property
    def document_count(self) -> int:
        return len({source for _, source in self._chunks})

    @property
    def chunk_count(self) -> int:
        return len(self._chunks)
