from __future__ import annotations

"""Command-line entrypoint for running one research question."""

import argparse

from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from orchestrator import ResearchAssistant


def parse_args() -> argparse.Namespace:
    """Parse question, failure-injection flags, real-search flag, and trace flag."""

    parser = argparse.ArgumentParser(description="Multi-agent research assistant with failure handling.")
    parser.add_argument("question", help="Research question to answer.")
    parser.add_argument(
        "--inject",
        action="append",
        choices=["malformed", "wrong", "timeout", "contradiction"],
        help="Inject a controlled failure. Can be passed multiple times.",
    )
    parser.add_argument("--real-search", action="store_true", help="Try Tavily search if TAVILY_API_KEY is set.")
    parser.add_argument("--trace", action="store_true", help="Print agent/tool trace.")
    return parser.parse_args()


def main() -> None:
    """Run the assistant and print the final answer plus optional trace."""

    args = parse_args()
    assistant = ResearchAssistant(failures=args.inject, use_tavily=args.real_search)
    state = assistant.run(args.question)
    console = Console()
    console.print(Panel(Text(state.final_answer), title="Final Answer", expand=False))
    if args.trace:
        console.print("\n[bold]Trace[/bold]")
        for trace in state.traces:
            console.print(Text(f"- {trace.agent}: {trace.action} - {trace.detail}"))


if __name__ == "__main__":
    main()
