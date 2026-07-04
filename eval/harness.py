from __future__ import annotations

"""Evaluation harness for clean, failure-injected, and ambiguous questions."""

from pathlib import Path

from tabulate import tabulate

from eval.test_questions import TEST_CASES
from orchestrator import ResearchAssistant


def evaluate() -> list[dict[str, str]]:
    """Run every test case and return rows for the pass/fail table."""

    rows = []
    for case in TEST_CASES:
        assistant = ResearchAssistant(failures=case["inject"])
        state = assistant.run(case["question"])
        final_lower = state.final_answer.lower()
        passed = all(term.lower() in final_lower for term in case["expect"])
        rows.append(
            {
                "id": case["id"],
                "injected": ", ".join(case["inject"]) or "none",
                "agents/tools": ", ".join(t.agent for t in state.traces[:5]),
                "pass": "PASS" if passed else "FAIL",
                "notes": summarize(state.final_answer),
            }
        )
    return rows


def summarize(answer: str) -> str:
    """Keep the eval table readable by shortening long final answers."""

    first = answer.splitlines()[0]
    return first[:110] + ("..." if len(first) > 110 else "")


def main() -> None:
    """Print the results table and save it to eval/results.md."""

    rows = evaluate()
    table = tabulate(rows, headers="keys", tablefmt="github")
    print(table)
    Path("eval/results.md").write_text(table + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
