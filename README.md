# agentic-rag-gcp

[![CI](https://github.com/credantus/agentic-rag-gcp/actions/workflows/ci.yml/badge.svg)](https://github.com/credantus/agentic-rag-gcp/actions/workflows/ci.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/release/python-3120/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A production-style **agentic RAG** service on GCP: LangGraph orchestrates routing, retrieval,
CRAG-style chunk grading, generation, and self-verification (faithfulness check with one
retry) over Gemini — served via FastAPI, evaluated with RAGAS, deployable to Cloud Run.

## 2. Graph

```mermaid
flowchart TD
    Q[question] --> ROUTE{route}
    ROUTE -->|direct| GENDIRECT[generate_direct]
    ROUTE -->|rag| RETRIEVE[retrieve]
    RETRIEVE --> GRADE[grade_chunks]
    GRADE --> GENERATE[generate]
    GENERATE --> VERIFY{verify}
    VERIFY -->|fail, 1 retry| GENERATE
    VERIFY -->|pass or retried| FINALIZE[finalize]
    GENDIRECT --> FINALIZE
    FINALIZE --> ANSWER[answer + citations + trace]
```

- **route** — classifies whether the question needs retrieval or can be answered directly.
- **grade_chunks** — LLM-as-judge filters out irrelevant retrieved chunks ([CRAG](https://arxiv.org/abs/2401.15884) pattern).
- **generate** — answers strictly from the filtered context, citing `[source]`.
- **verify** — self-checks faithfulness; on failure, regenerates once with feedback; if it
  fails again, `finalize` returns an honest "insufficient context" answer instead of a
  possibly-hallucinated one.

## 3. Why this repo exists

This is a **reference implementation**, not a production system — it's a GCP-first mirror of
the agentic RAG patterns I use in production at KeyPago (fintech BNPL), where the actual stack
is **AWS Bedrock AgentCore + LangGraph**. The corpus, prompts, and code here are written from
scratch and contain no proprietary data. If a role is GCP/Vertex-first, this repo shows the
same architecture decisions (routing, grading, self-verification, evals) translated to that
stack, with an honest, documented path from FAISS-local to Vertex AI Vector Search at scale.

## 4. Quickstart

Requires Python 3.12+ and a free [Gemini API key](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/credantus/agentic-rag-gcp.git
cd agentic-rag-gcp

python -m venv .venv && source .venv/bin/activate   # or: uv venv && source .venv/bin/activate
pip install -e ".[dev]"                              # or: uv pip install -e ".[dev]"

export GEMINI_API_KEY="your-key-here"

# Chunk + embed data/corpus/*.md into a local FAISS index
python -m agentic_rag.ingest

# Ask a question from the CLI-friendly Python API
python -c "
from agentic_rag.graph import run_query
result = run_query('How does the biometric KYC flow prevent replay attacks?')
print(result.answer)
print(result.citations)
"

# Or serve it as an API
python -m agentic_rag.api
curl -X POST localhost:8080/query -H 'Content-Type: application/json' \
  -d '{"question": "How does the biometric KYC flow prevent replay attacks?"}'
```

### Docker

```bash
docker build -t agentic-rag-gcp .
docker run -p 8080:8080 -e GEMINI_API_KEY="your-key-here" agentic-rag-gcp
```

Note: the ingest step (building `.index/`) currently needs to run before the container starts
serving retrieval-backed answers — see [§7 Production path](#7-production-path) for how this
moves to a build/deploy step rather than a runtime one.

### Tests

```bash
pytest -q       # no API key or network required — llm.complete is mocked in tests
ruff check .
```

## 5. Evaluation

The eval suite runs the compiled graph over a 15-question golden set and scores it with
[RAGAS](https://github.com/explodinggradients/ragas), using Gemini as the judge LLM:

```bash
pip install -e ".[evals]"
export GEMINI_API_KEY="your-key-here"
python -m agentic_rag.ingest        # if not already done
python evals/run_ragas.py
```

This prints a results table to stdout and writes `evals/results.json`. Metrics:

| Metric | What it measures |
|---|---|
| **faithfulness** | Is the answer grounded in the retrieved context, or does it hallucinate? |
| **answer_relevancy** | Does the answer actually address the question asked? |
| **context_precision** | Are the retrieved (and graded) chunks relevant to the question? |

Without `GEMINI_API_KEY` set, `run_ragas.py` exits early with instructions on how to get a
free key — it never fails silently or skips scoring.

## 6. Design decisions

- **CRAG-style grading over trusting top-k blindly.** A single embedding similarity cutoff
  frequently lets in tangentially-related chunks that derail generation. An LLM grading pass
  is slower and costs a few extra tokens, but directly reduces the "confidently wrong" failure
  mode that matters most for a support-facing agent.
- **Self-verification with exactly one retry.** Faithfulness checks catch hallucinated claims
  the generator invents even with good context. Capping retries at one keeps latency and cost
  bounded — if the second attempt still fails, the agent says "insufficient context" instead
  of looping or shipping an unverified answer.
- **FAISS locally, Vertex AI Vector Search in production.** `VectorStore` is a `Protocol` so
  the swap is a config flag (`AGRAG_STORE_BACKEND=vertex`), not a rewrite — see `store.py`'s
  `VertexVectorStore` skeleton and [§7](#7-production-path) for the concrete migration path.
  FAISS keeps this repo runnable by anyone with zero GCP setup.
- **Gemini free tier throughout.** `gemini-2.0-flash` and `text-embedding-004` both have
  generous free quotas, so the whole pipeline — ingest, query, and RAGAS evaluation — runs at
  $0 for a reviewer trying it out.

## 7. Production path

What changes to run this at scale, beyond swapping the store backend:

- **Deploy**: `Dockerfile` + `terraform/` provision Artifact Registry, a Secret Manager secret
  for `GEMINI_API_KEY`, and a Cloud Run v2 service (scale-to-zero by default). See
  [`terraform/README.md`](terraform/README.md).
- **Retrieval at scale**: switch `AGRAG_STORE_BACKEND=vertex` and implement
  `VertexVectorStore` against [Vertex AI Vector Search](https://cloud.google.com/vertex-ai/docs/vector-search/overview)
  — approximate nearest neighbor at millions of vectors, managed index updates, no
  single-container memory ceiling like FAISS has.
- **Ingestion pipeline**: move `ingest.py` out of the request path into a scheduled Cloud Run
  job or Cloud Build trigger on corpus changes, rather than a step run before `docker run`.
- **Observability**: `observability.py`'s stdout JSON logs are Cloud Logging-compatible
  out of the box; add Cloud Trace spans around each graph node and a Cloud Monitoring
  dashboard for latency/faithfulness-pass-rate over time.
- **Auth**: `terraform/main.tf` defaults to public ingress for demo purposes; production would
  set `allow_unauthenticated = false` and front the service with IAP or an API Gateway with
  API keys.
- **CI/CD**: extend `.github/workflows/ci.yml` with a build-and-push-to-Artifact-Registry job
  on `main`, followed by `gcloud run deploy` or a Terraform Cloud Run image-tag update.

## 8. Author

**Francisco Acero** — AI Engineer
[www.linkedin.com/in/francisco-acero](https://www.linkedin.com/in/francisco-acero)

## License

[MIT](LICENSE)
