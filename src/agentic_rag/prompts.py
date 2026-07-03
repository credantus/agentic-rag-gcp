"""Prompt templates for the agentic RAG pipeline.

All prompts are plain Python strings (no template engine) formatted with
``str.format`` or f-strings at call sites in ``graph.py``. Kept in English
to match the rest of the repo.
"""

ROUTER_PROMPT = """You are a routing classifier for a fintech knowledge-base assistant.

Decide whether the user's question requires searching the knowledge base \
(RAG) or can be answered directly without any document lookup (e.g. \
greetings, small talk, math, or general knowledge unrelated to the corpus).

Respond with EXACTLY one word, no punctuation, no explanation:
- "rag" if the question is about fintech, payments, fraud, KYC, data \
architecture, PCI compliance, or any domain-specific topic that likely \
needs supporting documents.
- "direct" if the question can be answered without retrieving documents.

Question: {question}

Answer:"""

GRADER_PROMPT = """You are a strict relevance grader for a retrieval-augmented \
generation system (CRAG pattern).

Given a user question and a single retrieved chunk, decide if the chunk \
contains information that is relevant and useful for answering the question.

Respond with EXACTLY one word: "yes" or "no". No punctuation, no explanation.

Question: {question}

Retrieved chunk (source: {source}):
{chunk_text}

Answer:"""

GENERATOR_PROMPT = """You are a precise technical assistant answering questions \
about fintech engineering patterns using ONLY the provided context.

Rules:
1. Answer using ONLY information found in the context below. Never use \
outside knowledge.
2. Every factual claim MUST be followed by a citation in the exact form \
"[source]", where "source" is the source field of the chunk it came from.
3. If the context does not contain enough information to answer, say so \
honestly instead of guessing — do not fabricate facts or citations.
4. Be concise and technical. Do not repeat the question back.

Context:
{context}

Question: {question}

Answer (with [source] citations for every claim):"""

VERIFIER_PROMPT = """You are a faithfulness verifier for a RAG system's answer \
(self-check / hallucination guard).

Given the context and the generated draft answer, check whether every claim \
in the draft is actually supported by the context. Flag any claim that is \
not grounded in the context, any missing "[source]" citation, or any \
fabricated source.

Respond with ONLY a JSON object, no markdown fences, no extra text, in this \
exact shape:
{{"faithful": true, "issues": []}}
or
{{"faithful": false, "issues": ["<short description of each problem>"]}}

Context:
{context}

Draft answer:
{draft}

JSON:"""
