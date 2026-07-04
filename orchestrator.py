from __future__ import annotations

"""Top-level state machine for the research assistant."""

from agents.claim_extractor import ClaimExtractor
from agents.planner import Planner
from agents.synthesizer import Synthesizer
from agents.workers import CrossCheckWorker, NumericWorker, RetrievalWorker
from state import RunState
from tools.flaky_tools import FailureSchedule


class ResearchAssistant:
    """Coordinates planner, workers, cross-checking, and synthesis."""

    def __init__(self, failures: list[str] | None = None, use_tavily: bool = False):
        """Create one assistant run configuration.

        failures controls injected tool failures. use_tavily optionally includes
        the Tavily adapter before local fallback tools.
        """

        self.schedule = FailureSchedule.from_names(failures)
        self.planner = Planner()
        self.retriever = RetrievalWorker(self.schedule, use_tavily=use_tavily)
        self.numeric = NumericWorker(self.schedule)
        self.cross_check = CrossCheckWorker()
        self.claim_extractor = ClaimExtractor()
        self.synthesizer = Synthesizer()

    def run(self, question: str) -> RunState:
        """Execute the full research flow and return the completed RunState."""

        state = RunState(question=question)
        state.plan = self.planner.plan(state)
        if state.plan.needs_clarification:
            self.synthesizer.synthesize(state)
            return state

        self.retriever.run(state)
        self.numeric.run(state)
        self.cross_check.run(state)
        self.claim_extractor.run(state)
        self.synthesizer.synthesize(state)
        return state
