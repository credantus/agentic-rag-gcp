# Medallion Architecture for Financial Event Warehouses

Fintech platforms generate a high volume of financial events — payment
authorizations, settlements, installment schedule changes, fraud decisions,
KYC outcomes — that need to be queryable both for near-real-time operational
dashboards and for slower, more rigorous analytics like regulatory reporting and
model training. The medallion architecture (bronze, silver, gold layers) is a
widely adopted pattern for structuring a data warehouse or lakehouse to serve
both needs from a single, auditable pipeline rather than maintaining separate,
divergent copies of the data for each consumer.

## Bronze Layer: Raw, Immutable Ingestion

The bronze layer is an append-only, schema-on-read landing zone that stores
events exactly as they were received from source systems — the payment
processor's webhook payload, the KYC vendor's API response, the fraud model's
raw scoring output — with minimal transformation beyond adding ingestion
metadata (ingestion timestamp, source system, a unique event ID). The guiding
principle for bronze is that it must be replayable: if a downstream
transformation bug is discovered weeks later, the fix should be re-runnable
against bronze to regenerate correct silver and gold data, which is only
possible if bronze was never mutated or overwritten in place. For financial
events specifically, bronze is also the natural home for the immutable audit
trail that regulators expect, since it preserves the exact payload received at
a specific point in time, before any business logic touched it.

## Silver Layer: Cleaned and Conformed

The silver layer applies deduplication, schema validation, type conformance,
and business-key resolution to bronze data, producing a set of clean,
queryable tables that still represent events at roughly their original grain
(one row per transaction, one row per KYC check) but are now trustworthy for
direct analytical use. This is where idempotency-key-based deduplication
happens for payment events that may have landed in bronze multiple times due to
webhook redelivery, and where a currency amount stored as a string in the raw
payload gets conformed into a typed decimal column with a consistent currency
code. Silver tables are also where slowly changing dimensions are typically
resolved — for example, tracking how a merchant's risk tier changed over time
by maintaining valid-from/valid-to timestamps rather than overwriting the
current value, which preserves the ability to ask "what was this merchant's
risk tier on the date of this transaction."

## Gold Layer: Business-Level Aggregates

The gold layer contains pre-aggregated, business-purpose-built tables designed
for direct consumption by dashboards, reporting tools, and ML feature
pipelines — daily transaction volume by merchant category, fraud rate by risk
band, installment default rate by cohort month. Gold tables intentionally
denormalize and pre-join data that would otherwise require expensive joins
across many silver tables at query time, trading storage and pipeline
complexity for fast, predictable query latency for the business users who
consume these tables directly in BI tools. A well-designed gold layer maps
closely to how the business actually asks questions, which means the gold
schema is driven by consumer requirements gathering, not simply generated
mechanically from the silver schema.

## Incremental Processing and Late-Arriving Data

Financial events do not always arrive in order — a chargeback can be reported
by a processor days after the original transaction, and a KYC vendor's final
verdict can arrive after a preliminary one was already ingested. A medallion
pipeline built on batch full-refreshes handles this correctly but wastefully;
production pipelines instead use incremental processing keyed on a watermark
(typically the event's ingestion or business timestamp) combined with merge/
upsert semantics at the silver layer, so that a late-arriving chargeback event
updates the existing transaction record rather than creating a duplicate or
being silently dropped. Getting late-arriving data right requires the pipeline
to re-materialize any gold aggregates that depend on the updated silver rows,
which is why gold-layer jobs are typically designed to be idempotent and
re-runnable for a given date partition rather than purely append-only.

## Governance and Access Control

Because bronze and silver layers often contain sensitive fields — PII in KYC
payloads, full card metadata in payment events — access control is typically
layered by medallion tier: bronze and silver access is restricted to data
engineering and specific compliance roles, while gold tables are broadly
accessible to analysts and dashboards precisely because the aggregation and
business-key resolution that happens on the way to gold is also where PII is
either dropped, masked, or replaced with a non-reversible surrogate key. This
makes the medallion structure double as a natural data governance boundary:
the further right a consumer sits in the pipeline, the less raw sensitive data
they are exposed to, which simplifies both access reviews and regulatory
audits of who can see what.
