"""Stage 4 contracts only: no LLM, MCP, dashboard or deployment implementation."""
from typing import Protocol
from .models import Paper


class SemanticAnalyzer(Protocol):
    def analyze(self, papers: list[Paper], evidence: dict) -> dict:
        """Return source-ID-linked claims, uncertainty and provider/prompt provenance."""
        ...


class ModelProvider(Protocol):
    def generate(self, messages: list[dict], tools: list[dict]) -> dict:
        """Provider-neutral message/tool result; Gemini/local adapters come later."""
        ...


class EvaluationHarness(Protocol):
    def evaluate(self, predictions: list[dict], references: list[dict]) -> dict:
        """Return task definitions, denominators and per-case results, not just a rate."""
        ...


# Future read-only MCP wrappers call OpenAlexClient / rank_papers, not duplicate
# their implementations. Dashboard reads exported JSON. Docker wraps the CLI.
