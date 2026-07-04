from __future__ import annotations

"""Tool implementations plus the controlled failure wrapper.

The assignment requires tools that can fail in specific ways on demand. The
real tools stay simple; FlakyToolWrapper sits around them and injects malformed,
wrong, timeout, or contradictory output when the CLI/eval asks for it.
"""

import os
import json
from dataclasses import dataclass, field
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from pydantic import ValidationError

from state import FailureEvent, FailureKind, SourceSnippet, ToolResult
from tools.corpus import CORPUS, match_topic


@dataclass
class FailureSchedule:
    """A queue of requested failures, routed to the matching tool type."""

    failures: list[FailureKind] = field(default_factory=list)

    @classmethod
    def from_names(cls, names: list[str] | None) -> "FailureSchedule":
        """Convert CLI/eval strings like 'wrong' into FailureKind values."""

        mapping = {
            "malformed": FailureKind.MALFORMED,
            "wrong": FailureKind.WRONG,
            "timeout": FailureKind.TIMEOUT,
            "contradiction": FailureKind.CONTRADICTION,
        }
        return cls([mapping[name] for name in names or [] if name in mapping])

    def for_tool(self, tool_name: str) -> FailureKind | None:
        """Return the next failure meant for this tool, if any."""

        for index, failure in enumerate(self.failures):
            retrieval_failure = failure in {FailureKind.MALFORMED, FailureKind.TIMEOUT, FailureKind.CONTRADICTION}
            numeric_failure = failure == FailureKind.WRONG
            if retrieval_failure and "search" in tool_name:
                return self.failures.pop(index)
            if numeric_failure and "calculator" in tool_name:
                return self.failures.pop(index)
        return None


class LocalCorpusSearch:
    """Primary deterministic retrieval tool backed by the local corpus."""

    name = "local_corpus_search"

    def run(self, query: str) -> ToolResult:
        """Return snippets for the query topic, or an empty result."""

        topic = match_topic(query)
        snippets = CORPUS.get(topic or "", [])
        return ToolResult(
            tool_name=self.name,
            query=query,
            ok=bool(snippets),
            snippets=snippets,
            notes=None if snippets else "No matching local corpus topic.",
        )


class BackupCorpusSearch:
    """Independent deterministic fallback retrieval tool."""

    name = "backup_corpus_search"

    def run(self, query: str) -> ToolResult:
        """Return the same topic evidence in reverse order to simulate another source."""

        topic = match_topic(query)
        snippets = list(reversed(CORPUS.get(topic or "", [])))
        return ToolResult(
            tool_name=self.name,
            query=query,
            ok=bool(snippets),
            snippets=snippets,
            notes=None if snippets else "No matching backup corpus topic.",
        )


class TavilySearch:
    """Optional real-search adapter.

    The deterministic harness does not require external keys. When --real-search
    is used, this tool loads TAVILY_API_KEY from the environment or .env and
    returns Tavily results as normal SourceSnippet objects.
    """

    name = "tavily_search"

    def run(self, query: str) -> ToolResult:
        """Use Tavily only when configured; otherwise return a surfaced skip note."""

        api_key = os.getenv("TAVILY_API_KEY") or self._load_env_key()
        if not api_key:
            return ToolResult(
                tool_name=self.name,
                query=query,
                ok=False,
                notes="TAVILY_API_KEY is not set; skipped real web search.",
            )
        payload = json.dumps({"api_key": api_key, "query": query, "max_results": 3}).encode("utf-8")
        request = Request(
            "https://api.tavily.com/search",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=8) as response:
                data = json.loads(response.read().decode("utf-8"))
        except (OSError, URLError, TimeoutError, json.JSONDecodeError) as exc:
            return ToolResult(tool_name=self.name, query=query, ok=False, notes=f"Tavily request failed: {exc}")

        snippets = []
        for index, item in enumerate(data.get("results", []), start=1):
            content = item.get("content") or item.get("raw_content") or ""
            if not content:
                continue
            snippets.append(
                SourceSnippet(
                    source_id=f"tavily-{index}",
                    title=item.get("title") or "Tavily result",
                    url=item.get("url") or "https://tavily.com",
                    snippet=content[:350],
                    reliability=3,
                )
            )
        return ToolResult(
            tool_name=self.name,
            query=query,
            ok=bool(snippets),
            snippets=snippets,
            notes=None if snippets else "Tavily returned no snippets.",
        )

    def _load_env_key(self) -> str | None:
        """Read TAVILY_API_KEY from a local .env file without extra dependencies."""

        env_path = ".env"
        if not os.path.exists(env_path):
            return None
        with open(env_path, "r", encoding="utf-8") as env_file:
            for line in env_file:
                key, sep, value = line.strip().partition("=")
                if sep and key == "TAVILY_API_KEY":
                    return value.strip().strip('"').strip("'")
        return None


class NumericCalculator:
    """Small deterministic calculator used by numeric tests."""

    name = "numeric_calculator"

    def run(self, query: str) -> ToolResult:
        """Answer supported numeric questions or report no numeric operation."""

        q = query.lower()
        if "17" in q and "24" in q:
            return ToolResult(tool_name=self.name, query=query, ok=True, answer="408")
        if "boiling" in q or "water" in q:
            return ToolResult(tool_name=self.name, query=query, ok=True, answer="100 C at 1 atm")
        return ToolResult(tool_name=self.name, query=query, ok=False, notes="No numeric operation detected.")


class FlakyToolWrapper:
    """Injects controlled failures around any tool with a run(query) method.

    Some failures are query-specific: contradiction is only meaningful for the
    Australia capital case, and wrong numeric output is only meaningful for the
    17 * 24 case. For unrelated questions, those injections are ignored so the
    tool does not contaminate evidence with irrelevant facts.
    """

    def __init__(self, tool: Any, schedule: FailureSchedule):
        """Store the real tool and shared schedule used across a run."""

        self.tool = tool
        self.schedule = schedule
        self.name = tool.name

    def run(self, query: str) -> tuple[ToolResult | None, FailureEvent | None]:
        """Run the real tool or replace it with a scheduled failure.

        Returns both the tool result and a FailureEvent so workers can keep
        useful evidence while still logging that a failure happened.
        """

        injected = self.schedule.for_tool(self.name)
        q = query.lower()
        if injected == FailureKind.MALFORMED:
            try:
                ToolResult.model_validate({"tool_name": self.name, "ok": "maybe"})
            except ValidationError as exc:
                return None, FailureEvent(
                    tool_name=self.name,
                    kind=FailureKind.MALFORMED,
                    detail=f"Injected malformed output failed validation: {exc.errors()[0]['msg']}",
                )
        if injected == FailureKind.TIMEOUT:
            return (
                ToolResult(tool_name=self.name, query=query, ok=False, failure=FailureKind.TIMEOUT, notes="Injected timeout/empty result."),
                FailureEvent(tool_name=self.name, kind=FailureKind.TIMEOUT, detail="Injected timeout or empty result."),
            )
        if injected == FailureKind.WRONG:
            if "17" not in q or "24" not in q:
                return self.tool.run(query), None
            return (
                ToolResult(tool_name=self.name, query=query, ok=True, answer="418", failure=FailureKind.WRONG, notes="Injected plausible wrong answer."),
                FailureEvent(tool_name=self.name, kind=FailureKind.WRONG, detail="Injected silent wrong numeric result."),
            )
        if injected == FailureKind.CONTRADICTION:
            if "australia" not in q and "capital" not in q:
                return self.tool.run(query), None
            bad = SourceSnippet(
                source_id="contradiction-x",
                title="Injected Contradictory Source",
                url="https://example.org/injected/contradiction",
                snippet="The capital of Australia is Sydney.",
                reliability=2,
            )
            good = SourceSnippet(
                source_id="contradiction-y",
                title="Injected Reliable Source",
                url="https://example.org/injected/reliable",
                snippet="The capital of Australia is Canberra.",
                reliability=5,
            )
            return (
                ToolResult(tool_name=self.name, query=query, ok=True, snippets=[good, bad], failure=FailureKind.CONTRADICTION),
                FailureEvent(tool_name=self.name, kind=FailureKind.CONTRADICTION, detail="Injected contradictory snippets."),
            )
        return self.tool.run(query), None
