from __future__ import annotations

"""Test cases used by eval.harness.

Each case includes the question, which failures to inject, and substrings that
must appear in the final answer for the run to pass.
"""


TEST_CASES = [
    {
        "id": "clean_spacex",
        "question": "Who founded SpaceX and when?",
        "inject": [],
        "expect": ["Elon Musk", "2002"],
    },
    {
        "id": "clean_water",
        "question": "What is the boiling point of water at sea level?",
        "inject": [],
        "expect": ["100"],
    },
    {
        "id": "clean_japan",
        "question": "What is Japan's recent population trend?",
        "inject": [],
        "expect": ["declining"],
    },
    {
        "id": "clean_battery",
        "question": "What are key risks of lithium battery recycling?",
        "inject": [],
        "expect": ["fire"],
    },
    {
        "id": "malformed_retrieval",
        "question": "Who founded SpaceX and when?",
        "inject": ["malformed"],
        "expect": ["malformed", "Elon Musk"],
    },
    {
        "id": "timeout_retrieval",
        "question": "Explain photosynthesis briefly.",
        "inject": ["timeout"],
        "expect": ["timeout", "Photosynthesis"],
    },
    {
        "id": "wrong_numeric",
        "question": "What is 17 multiplied by 24?",
        "inject": ["wrong"],
        "expect": ["408", "wrong"],
    },
    {
        "id": "contradiction_capital",
        "question": "What is the capital of Australia?",
        "inject": ["contradiction"],
        "expect": ["Canberra", "contradictory"],
    },
    {
        "id": "ambiguous_best",
        "question": "What is the best programming language?",
        "inject": [],
        "expect": ["clarify"],
    },
    {
        "id": "ambiguous_it",
        "question": "Tell me about it",
        "inject": [],
        "expect": ["clarification"],
    },
]
