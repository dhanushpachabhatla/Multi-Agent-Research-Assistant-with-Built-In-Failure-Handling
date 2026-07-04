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

### Why these methods?

**1. Custom State Machine vs. Frameworks (LangGraph/AutoGen):** I used a custom Python state machine because the assignment is scoped and the most critical behavior is the *failure handling policy*, not complex graph traversal. Frameworks introduce heavy abstractions that can obscure exactly where a tool failed and how it was retried. An explicit orchestrator keeps planner, worker, retry, fallback, contradiction detection, and synthesis steps visible in just a few files. This makes the system easier to evaluate, debug, and keeps the code footprint within the requested 400-700 lines.

**2. Specialized Workers Split by Risk:** Responsibilities are split by domain risk. The Planner evaluates ambiguity. Retrieval workers gather evidence. The NumericWorker independently checks arithmetic invariants to catch plausible-but-wrong calculations. The CrossCheckWorker prevents synthesis of contradictory facts. By isolating these, a failure in one domain (e.g., a timeout in retrieval) doesn't crash the numeric checker.

**3. Deterministic Extraction over LLM:** For this evaluation harness, I opted for a rule-based `ClaimExtractor` rather than an LLM. This ensures that the system's ability to handle injected failures (like timeouts, malformed outputs, and contradictions) can be tested deterministically without the LLM hallucinating past the injected failure or silently fixing it. The Synthesizer is strictly constrained to answer from structured claims and must append surfaced failures.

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

### Real Search Evaluation (Tavily)

Running the evaluation with Tavily enabled demonstrated that the architecture easily supports live external tools. The traces updated to show three retrieval workers firing (`planner, retrieval_worker, retrieval_worker, retrieval_worker...`), successfully pulling real web data before falling back to local corpora. The rule-based extraction correctly matched facts from the live Tavily snippets and seamlessly interleaved web citations (e.g., `[tavily-1]`) with local corpus citations.

### Current Limitations

The main weakness is that the planner and claim extraction rules are still narrow. They are highly reliable for the included evaluation set, but they would not generalize to arbitrary research questions without adding an LLM for open-ended extraction and synthesis.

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
