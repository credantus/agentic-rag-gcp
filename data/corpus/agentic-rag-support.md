# Agentic RAG for Fintech Customer Support

Customer support in fintech has a shape that makes naive RAG chatbots
risky: a large fraction of incoming questions are account-specific ("why was my
payment declined", "when is my next installment due") rather than general
knowledge questions answerable from a static knowledge base, and a wrong answer
about money carries real consequences — a customer told the wrong due date may
incur a late fee, and a hallucinated policy statement can create a compliance
exposure. Agentic RAG addresses this by wrapping retrieval-augmented generation
in a graph of explicit decision steps, rather than a single prompt-and-retrieve
call, so that the system can decide *when* to retrieve, *what* to retrieve, and
*whether its own answer is trustworthy* before it ever reaches the customer.

## Why Routing Matters

The first decision an agentic support system must make is whether a question
even needs retrieval. Many incoming messages are conversational ("thanks",
"is anyone there") or require an account lookup via a tool call rather than a
knowledge base search, and forcing every message through a retrieval step wastes
latency and can actually hurt answer quality by injecting irrelevant context
into questions that did not need it. A routing step — typically a small, fast
LLM call or a classifier — categorizes the incoming question and directs it down
the appropriate path: direct response, tool-call for account data, or knowledge
base retrieval. Getting routing right is disproportionately valuable because
every downstream node inherits the routing decision's mistakes; a support
question misrouted to direct-answer will produce a confident-sounding but
ungrounded response instead of correctly deferring to retrieved policy text.

## Corrective Retrieval (CRAG-Style Grading)

Standard RAG assumes that the top-k retrieved chunks are relevant, but
similarity search alone frequently returns chunks that are topically close
without actually answering the question — a chunk about general refund policy
retrieved for a question about a specific BNPL late-fee waiver, for instance.
Corrective RAG (CRAG) patterns insert a grading step after retrieval, where an
LLM judges each retrieved chunk for genuine relevance to the specific question
before it is passed to the generation step, discarding chunks that pass the
similarity threshold but fail the relevance judgment. This second-pass grading
catches a class of error that vector similarity alone cannot: a chunk can be
semantically close to a question's topic while still failing to actually
address what was asked, and grading is what prevents that near-miss chunk from
polluting the final answer with irrelevant or subtly contradictory detail.

## Self-Verification Before Responding

Even with well-grounded, relevant retrieved chunks, a generation step can still
drift into unsupported claims, especially on multi-part questions where part of
the answer is grounded and part is not. A self-verification step re-reads the
generated draft against the retrieved context specifically to check
faithfulness — does every claim in the draft trace back to something actually
present in the context — and flags any unsupported claim as an issue. When
verification fails, the system does not simply apologize and stop; it feeds the
specific issues back into a single regeneration attempt, giving the generation
step a concrete list of what needs to be fixed rather than asking it to guess
what went wrong. If the regenerated answer still fails verification, the honest
fallback is to tell the customer the system does not have enough grounded
information to answer confidently, rather than presenting a second unverified
guess as if it were reliable — a support agent that is honest about its limits
preserves more trust over time than one that occasionally sounds right by luck.

## Citations as a Trust Mechanism

Every answer produced by the generation step is required to cite the specific
source chunk it drew from, using an inline marker tied back to the source
document. Citations serve two audiences simultaneously: the customer, who can
verify a claim about a fee or a policy against the linked source document
directly instead of taking the agent's word for it, and the support operations
team, who can audit which knowledge base articles are actually driving customer
answers and identify which articles are stale, ambiguous, or missing coverage
for a class of question the agent keeps struggling with. A generation prompt
that demands citations also indirectly improves faithfulness, because a model
forced to attribute each claim to a specific source is less likely to blend in
information from outside the provided context.

## Escalation to Human Agents

An agentic RAG support system is not designed to fully replace human agents; it
is designed to resolve the routine majority of questions and cleanly hand off
the remainder. Clear escalation triggers — verification failing twice, the
router detecting a question type outside the system's scope (disputes,
complaints, anything with legal or regulatory sensitivity), or the customer
explicitly asking for a human — should produce a clean handoff that includes
the full conversation trace and the system's own retrieval and verification
history, not just the raw transcript. Handing a human agent the system's
internal trace (what was retrieved, what was graded out, why verification
failed) lets the human agent resolve the case faster than starting from zero,
and it turns every escalation into a diagnostic signal the support engineering
team can use to identify gaps in the knowledge base or the routing logic.
