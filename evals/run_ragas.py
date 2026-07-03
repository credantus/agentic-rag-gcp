"""Run the golden question set through the agent and score it with RAGAS.

Usage::

    export GEMINI_API_KEY=...   # https://aistudio.google.com/apikey (free tier)
    python evals/run_ragas.py

Metrics: faithfulness, answer_relevancy, context_precision — all scored by
Gemini acting as the RAGAS judge LLM (wrapped via ``langchain-google-genai``
+ ``ragas.llms.LangchainLLMWrapper``), so no OpenAI key is required.

Output: a per-metric average table on stdout plus a per-question breakdown
written to ``evals/results.json``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow running as `python evals/run_ragas.py` without installing the package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

GOLDEN_PATH = Path(__file__).resolve().parent / "golden.jsonl"
RESULTS_PATH = Path(__file__).resolve().parent / "results.json"

GEMINI_KEY_HELP = """
GEMINI_API_KEY is not set — RAGAS needs it to run Gemini as the judge LLM.

Get a free key in ~30 seconds:
  1. Open https://aistudio.google.com/apikey
  2. Click "Create API key" (no billing required for the free tier)
  3. export GEMINI_API_KEY=your-key-here

Then re-run: python evals/run_ragas.py
""".strip()


def _load_golden_set() -> list[dict[str, str]]:
    with GOLDEN_PATH.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main() -> None:
    from agentic_rag.config import get_settings

    settings = get_settings()
    if not settings.gemini_api_key:
        print(GEMINI_KEY_HELP, file=sys.stderr)
        sys.exit(1)

    # Imported after the API key check so a missing key fails fast, before
    # paying the cost of importing ragas/langgraph/etc.
    from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
    from ragas import evaluate
    from ragas.dataset_schema import EvaluationDataset
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.metrics import AnswerRelevancy, ContextPrecision, Faithfulness

    from agentic_rag.graph import run_query

    golden_set = _load_golden_set()
    print(f"Running {len(golden_set)} golden questions through the agent...\n")

    rows: list[dict[str, object]] = []
    for i, item in enumerate(golden_set, start=1):
        question = item["question"]
        result = run_query(question, settings)
        rows.append(
            {
                "user_input": question,
                "response": result.answer,
                # Real text of the graded chunks used to ground the answer (not
                # citation tags) — required for faithfulness/context_precision
                # to score against actual retrieved content.
                "retrieved_contexts": result.retrieved_contexts or [""],
                "reference": item["ground_truth"],
            }
        )
        print(f"  [{i}/{len(golden_set)}] route={result.route:<6} {question[:70]}")

    judge_llm = LangchainLLMWrapper(
        ChatGoogleGenerativeAI(model=settings.gemini_model, google_api_key=settings.gemini_api_key)
    )
    judge_embeddings = LangchainEmbeddingsWrapper(
        GoogleGenerativeAIEmbeddings(
            model="models/embedding-001", google_api_key=settings.gemini_api_key
        )
    )

    metrics = [
        Faithfulness(llm=judge_llm),
        AnswerRelevancy(llm=judge_llm, embeddings=judge_embeddings),
        ContextPrecision(llm=judge_llm),
    ]

    print("\nScoring with RAGAS (this calls Gemini once per metric per row)...")
    # RAGAS 0.3.x requires an EvaluationDataset, not a raw list[dict].
    dataset = EvaluationDataset.from_list(rows)
    result = evaluate(dataset=dataset, metrics=metrics, llm=judge_llm)

    _print_summary_table(result)
    _write_results_json(rows, result)
    print(f"\nFull results written to {RESULTS_PATH}")


def _print_summary_table(result) -> None:
    scores = result.scores  # list[dict[str, float]], one dict per row
    metric_names = list(scores[0].keys()) if scores else []
    averages = {name: sum(row[name] for row in scores) / len(scores) for name in metric_names}

    print("\n" + "=" * 50)
    print(f"{'Metric':<25}{'Average':>10}")
    print("-" * 50)
    for name, avg in averages.items():
        print(f"{name:<25}{avg:>10.3f}")
    print("=" * 50)


def _write_results_json(rows: list[dict[str, object]], result) -> None:
    scores = result.scores
    per_question = [
        {"question": row["user_input"], "answer": row["response"], **score}
        for row, score in zip(rows, scores, strict=True)
    ]
    metric_names = list(scores[0].keys()) if scores else []
    averages = {name: sum(row[name] for row in scores) / len(scores) for name in metric_names}

    RESULTS_PATH.write_text(
        json.dumps({"averages": averages, "per_question": per_question}, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
