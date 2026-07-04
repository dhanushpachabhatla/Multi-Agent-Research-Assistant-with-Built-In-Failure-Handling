# Multi-Agent Research Assistant with Failure Handling

## Architecture

```text
User question
    |
    v
Planner
  - decomposes the question into 2-4 subtasks
  - asks for clarification when the question is underspecified
    |
    v
RetrievalWorker --------------------+
  - local corpus search              |
  - backup corpus search             |
  - optional Tavily adapter           |
                                    v
NumericWorker ----------------> CrossCheckWorker
  - calculator/checker          - compares snippets
  - independent numeric check   - flags contradictions
                                    |
                                    v
ClaimExtractor
  - turns snippets into cited claims
                                    |
                                    v
Synthesizer
  - merges claims
  - emits inline citations
  - reports unresolved failures
```

I used a custom Python state machine instead of LangGraph because the assignment is small and the important behavior is the failure policy, not framework usage. The explicit orchestrator keeps planner, worker, retry, fallback, contradiction detection, and synthesis steps visible in a few files. That makes the system easier to evaluate and debug, and it keeps the total code size close to the requested 400-700 line range.

Responsibilities are split by risk. The Planner decides what work is needed. Retrieval workers gather evidence from distinct tools. The NumericWorker independently checks arithmetic and simple factual consistency. The CrossCheckWorker compares evidence before synthesis. The ClaimExtractor turns snippets into structured claims with citation IDs. The Synthesizer is only allowed to answer from structured state and must include citations and surfaced failures.

## Failure-Handling Policy

All tools are wrapped by `FlakyToolWrapper`, which can inject controlled failures through `--inject malformed`, `--inject wrong`, `--inject timeout`, or `--inject contradiction`.

Malformed output is validated with Pydantic. If validation fails, the failure is logged, the tool is retried once, and the system continues with fallback evidence if retry fails.

Timeout or empty result is logged as a failure. The retrieval worker then continues to the next source instead of producing an uncited answer.

Plausible wrong numeric output is treated as a silent failure. The NumericWorker recomputes known arithmetic locally and rejects inconsistent calculator output. The final answer reports that the wrong result was detected.

Contradictory sources are not merged silently. The CrossCheckWorker records the disagreement, and the Synthesizer explicitly says which sources conflict. For the Australia capital test, the final answer names Canberra as the best-supported answer while surfacing the contradictory Sydney source.

## Evaluation Results

The harness runs 10 cases: 4 clean questions, 4 injected failure questions, and 2 ambiguous questions. The agents/tools column shows the first trace entries, so repeated worker names usually mean the same worker called multiple tools or retried after a failure.

| id                    | injected      | agents/tools                                                                    | pass   | notes                                                                                                             |
|-----------------------|---------------|---------------------------------------------------------------------------------|--------|-------------------------------------------------------------------------------------------------------------------|
| clean_spacex          | none          | planner, retrieval_worker, retrieval_worker, numeric_worker, cross_check_worker | PASS   | SpaceX was founded by Elon Musk in 2002. [space-a] [space-b]                                                      |
| clean_water           | none          | planner, retrieval_worker, retrieval_worker, numeric_worker, cross_check_worker | PASS   | At sea level, pure water boils at about 100 degrees Celsius under standard atmospheric pressure. [water-a] [wa... |
| clean_japan           | none          | planner, retrieval_worker, retrieval_worker, numeric_worker, cross_check_worker | PASS   | Japan's population is roughly 124 million in the cited sources, and the trend is downward. [japan-a] [japan-b]    |
| clean_battery         | none          | planner, retrieval_worker, retrieval_worker, numeric_worker, cross_check_worker | PASS   | Lithium battery recycling can reduce mineral demand, but cited risks include fire, thermal runaway, toxic expo... |
| malformed_retrieval   | malformed     | planner, retrieval_worker, retrieval_worker, numeric_worker, cross_check_worker | PASS   | SpaceX was founded by Elon Musk in 2002. [space-a] [space-b]                                                      |
| timeout_retrieval     | timeout       | planner, retrieval_worker, retrieval_worker, retrieval_worker, numeric_worker   | PASS   | Photosynthesis converts light energy, carbon dioxide, and water into sugars while releasing oxygen. [photo-b] ... |
| wrong_numeric         | wrong         | planner, retrieval_worker, retrieval_worker, numeric_worker, numeric_worker     | PASS   | 17 multiplied by 24 is 408.                                                                                       |
| contradiction_capital | contradiction | planner, retrieval_worker, retrieval_worker, retrieval_worker, numeric_worker   | PASS   | The best-supported answer is Canberra, but one contradictory source claims Sydney. [contradiction-y] [contradi... |
| ambiguous_best        | none          | planner, synthesizer                                                            | PASS   | I need clarification before answering: Can you clarify the subject, time frame, and criteria you want me to us... |
| ambiguous_it          | none          | planner, synthesizer                                                            | PASS   | I need clarification before answering: Can you clarify the subject, time frame, and criteria you want me to us... |

The system did well at making injected failures visible in the final answer. It also avoided over-answering ambiguous prompts by asking for clarification.

The main weakness is that the planner and claim extraction rules are still narrow. They are reliable for the included evaluation set, but they would not generalize to arbitrary research questions without adding broader extraction logic, a real retrieval backend, and possibly an LLM for open-ended synthesis.

## One Failure Mode Not Handled

The system does not fully handle coordinated misinformation, where multiple low-quality sources repeat the same false claim. Cross-checking only helps when sources differ or when a numeric invariant catches the error. In production, I would add source reputation metadata, recency checks, canonical source preference, and external fact-checking for high-impact claims.

## Production Scaling

At 100x query volume, I would move tool execution to an async queue, cache source lookups, deduplicate equivalent subtasks, and add per-tool circuit breakers. I would also separate deterministic evaluation from live-search evaluation, store structured traces for observability, and use model-based synthesis only after evidence validation is complete. Real Tavily and Wikipedia workers would be useful, but they should remain behind the same typed tool contract and failure wrapper used by the deterministic tools.

## Running

```bash
.venv\Scripts\python.exe main.py "Who founded SpaceX and when?" --trace
.venv\Scripts\python.exe main.py "What is the capital of Australia?" --inject contradiction --trace
.venv\Scripts\python.exe -m eval.harness
```

Optional real-search mode is exposed as `--real-search`. It checks for `TAVILY_API_KEY` in the environment or `.env`, converts Tavily results into the same `SourceSnippet` shape as local corpus results, and keeps them only in the per-run `RunState`. The deterministic harness does not require external APIs.
