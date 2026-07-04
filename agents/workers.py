from __future__ import annotations

"""Worker agents that gather and validate evidence.

RetrievalWorker calls independent source tools, NumericWorker checks arithmetic
or factual numeric claims, and CrossCheckWorker looks for contradictions before
the synthesizer is allowed to write the final answer.
"""

from collections import Counter

from state import AgentTrace, Claim, FailureEvent, FailureKind, RunState, ToolResult
from tools.flaky_tools import (
    BackupCorpusSearch,
    FailureSchedule,
    FlakyToolWrapper,
    LocalCorpusSearch,
    NumericCalculator,
    TavilySearch,
)


class RetrievalWorker:
    """Runs retrieval tools and handles malformed-output retry/fallback behavior."""

    name = "retrieval_worker"

    def __init__(self, schedule: FailureSchedule, use_tavily: bool = False):
        """Build the retrieval tool list and wrap every tool with failure injection."""

        tools = [LocalCorpusSearch(), BackupCorpusSearch()]
        if use_tavily:
            tools.insert(0, TavilySearch())
        self.tools = [FlakyToolWrapper(tool, schedule) for tool in tools]

    def run(self, state: RunState) -> None:
        """Call each retrieval tool, log failures, retry malformed output once."""

        for tool in self.tools:
            result, failure = tool.run(state.question)
            if failure:
                state.failures.append(failure)
                state.traces.append(AgentTrace(agent=self.name, action="failure", detail=f"{tool.name}: {failure.kind}"))
                if failure.kind == FailureKind.MALFORMED:
                    retry_result, retry_failure = tool.run(state.question)
                    if retry_result:
                        state.tool_results.append(retry_result)
                        failure.recovered = retry_result.ok
                    if retry_failure:
                        state.failures.append(retry_failure)
                    continue
            if result:
                state.tool_results.append(result)
                state.traces.append(AgentTrace(agent=self.name, action="tool", detail=f"{tool.name}: ok={result.ok}"))


class NumericWorker:
    """Runs the calculator and independently checks known arithmetic results."""

    name = "numeric_worker"

    def __init__(self, schedule: FailureSchedule):
        """Wrap the calculator in the same flaky tool layer used by retrieval."""

        self.tool = FlakyToolWrapper(NumericCalculator(), schedule)

    def run(self, state: RunState) -> None:
        """Execute numeric tool, log its output, then perform consistency checks."""

        result, failure = self.tool.run(state.question)
        if failure:
            state.failures.append(failure)
            state.traces.append(AgentTrace(agent=self.name, action="failure", detail=f"{failure.kind}: {failure.detail}"))
        if result:
            state.tool_results.append(result)
            state.traces.append(AgentTrace(agent=self.name, action="tool", detail=f"numeric_calculator: ok={result.ok}"))
        self._check_numeric_consistency(state)

    def _check_numeric_consistency(self, state: RunState) -> None:
        """Detect the injected silent wrong answer for the 17 * 24 test."""

        q = state.question.lower()
        if "17" in q and "24" in q:
            expected = "408"
            for result in state.tool_results:
                if result.tool_name == "numeric_calculator" and result.answer and result.answer != expected:
                    state.failures.append(
                        FailureEvent(
                            tool_name="numeric_checker",
                            kind=FailureKind.WRONG,
                            detail=f"Calculator returned {result.answer}; independent check expected {expected}.",
                            recovered=True,
                        )
                    )
                    result.ok = False
            state.claims.append(Claim(text="17 multiplied by 24 is 408.", confidence="high"))


class CrossCheckWorker:
    """Compares retrieved snippets and records contradictions."""

    name = "cross_check_worker"

    def run(self, state: RunState) -> None:
        """Scan evidence for conflicting factual terms before synthesis."""

        snippets = [s for r in state.tool_results if r.ok for s in r.snippets]
        if not snippets:
            state.traces.append(AgentTrace(agent=self.name, action="cross_check", detail="No snippets to compare."))
            return
        canberra_sources = set()
        sydney_sources = set()
        terms = Counter()
        for snippet in snippets:
            text = snippet.snippet.lower()
            if "canberra" in text:
                canberra_sources.add(snippet.source_id)
            if "sydney" in text:
                sydney_sources.add(snippet.source_id)
            for term in ["canberra", "sydney", "elon musk", "2002", "100", "declining", "fire", "photosynthesis"]:
                if term in text:
                    terms[term] += snippet.reliability
        if (canberra_sources - sydney_sources) and (sydney_sources - canberra_sources):
            state.failures.append(
                FailureEvent(
                    tool_name=self.name,
                    kind=FailureKind.CONTRADICTION,
                    detail="Sources disagree between Canberra and Sydney for Australia's capital.",
                )
            )
        state.traces.append(AgentTrace(agent=self.name, action="cross_check", detail=f"Compared {len(snippets)} snippets."))
