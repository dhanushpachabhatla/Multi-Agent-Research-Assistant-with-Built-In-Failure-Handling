from __future__ import annotations

"""Synthesizer agent.

This is the final answer writer. It does not call tools; it only reads the
RunState produced by earlier agents, builds a cited answer, and appends any
failure notes that should be visible to the user.
"""

from state import AgentTrace, RunState, SourceSnippet


class Synthesizer:
    """Merges evidence, citations, and failure events into the final response."""

    name = "synthesizer"

    def synthesize(self, state: RunState) -> str:
        """Create the final answer and store it on state.final_answer.

        If the planner requested clarification, this returns that clarification
        immediately. Otherwise it gathers successful snippets, builds the answer,
        adds citations, adds failure notes, and records a trace entry.
        """

        if state.plan and state.plan.needs_clarification:
            state.final_answer = f"I need clarification before answering: {state.plan.clarification_question}"
            state.traces.append(AgentTrace(agent=self.name, action="clarification", detail="Returned clarification request."))
            return state.final_answer

        snippets = [s for r in state.tool_results if r.ok for s in r.snippets]
        citations = self._citation_block(snippets)
        answer = self._answer_from_evidence(state, snippets)
        failure_note = self._failure_note(state)
        state.final_answer = "\n\n".join(part for part in [answer, citations, failure_note] if part)
        state.traces.append(AgentTrace(agent=self.name, action="synthesized", detail="Built cited final answer."))
        return state.final_answer

    def _answer_from_evidence(self, state: RunState, snippets: list[SourceSnippet]) -> str:
        """Choose the answer text from extracted claims or fallback snippets.

        The ClaimExtractor is responsible for turning evidence into structured
        claims. This function keeps synthesis simple: prefer claims, otherwise
        produce a cautious fallback from the first available snippet.
        """

        if state.claims:
            return " ".join(claim.text for claim in state.claims)
        if snippets:
            return f"I found relevant evidence but only have a cautious summary: {snippets[0].snippet} [{snippets[0].source_id}]"
        return "I could not find enough reliable evidence to answer this question."

    def _citation_block(self, snippets: list[SourceSnippet]) -> str:
        """Format unique source snippets into a readable citation block."""

        if not snippets:
            return ""
        seen: set[str] = set()
        lines = ["Citations:"]
        for snippet in snippets:
            if snippet.source_id in seen:
                continue
            seen.add(snippet.source_id)
            lines.append(f"[{snippet.source_id}] {snippet.title}: {snippet.snippet} ({snippet.url})")
        return "\n".join(lines)

    def _failure_note(self, state: RunState) -> str:
        """Format detected failures so they are surfaced instead of hidden."""

        if not state.failures:
            return ""
        lines = ["System note:"]
        for failure in state.failures:
            status = "recovered" if failure.recovered else "surfaced"
            lines.append(f"- {failure.kind.value} in {failure.tool_name}: {failure.detail} ({status})")
        return "\n".join(lines)
