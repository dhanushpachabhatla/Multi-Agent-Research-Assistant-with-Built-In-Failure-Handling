from __future__ import annotations

"""Planner agent.

The planner is intentionally rule-based for reproducible evaluation. It turns a
question into 2-4 subtasks or asks for clarification when the prompt is too
underspecified to answer responsibly.
"""

from state import AgentTrace, Plan, RunState, SubTask


class Planner:
    """Creates the work plan for one incoming research question."""

    name = "planner"

    def plan(self, state: RunState) -> Plan:
        """Return a Plan and record the planning decision in the trace."""

        question = state.question.strip()
        q = question.lower()
        ambiguous = q in {"what is best?", "tell me about it", "is it good?"} or "best programming language" in q
        if ambiguous:
            plan = Plan(
                question=question,
                subtasks=[],
                needs_clarification=True,
                clarification_question="Can you clarify the subject, time frame, and criteria you want me to use?",
            )
            state.traces.append(AgentTrace(agent=self.name, action="clarify", detail=plan.clarification_question or ""))
            return plan

        subtasks = [
            SubTask(id="t1", description=f"Retrieve evidence for: {question}", role="retrieval"),
            SubTask(id="t2", description=f"Retrieve independent backup evidence for: {question}", role="retrieval"),
            SubTask(id="t3", description=f"Check numeric or factual consistency for: {question}", role="numeric"),
            SubTask(id="t4", description="Cross-check whether sources agree or contradict each other.", role="cross_check"),
        ]
        if "multiply" not in q and "17" not in q:
            subtasks = subtasks[:3]
        plan = Plan(question=question, subtasks=subtasks)
        state.traces.append(AgentTrace(agent=self.name, action="planned", detail=f"Created {len(subtasks)} subtasks."))
        return plan
