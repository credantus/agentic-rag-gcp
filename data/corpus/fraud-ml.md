# Fraud Detection with Classical ML and Rules

Fraud detection in fintech is rarely solved by a single model. Production
systems combine a deterministic rules engine with one or more classical machine
learning models, because rules give instant, explainable coverage for known
fraud patterns while ML models catch the drifting, harder-to-articulate patterns
that rules cannot keep up with. Treating this as an either/or choice is a common
mistake: the rules engine and the ML model are complementary layers in the same
pipeline, not competing approaches.

## Why Rules Still Matter

A rules engine evaluates simple, explainable conditions — velocity checks
(more than N transactions in M minutes from the same card), geographic
impossibility (a transaction in two distant cities within an implausible time
window), device fingerprint mismatches, and known bad actor lists (blocked
emails, cards, or device IDs). Rules have three properties that ML models
struggle to match: they are instantly explainable to a compliance reviewer or an
auditor, they can be deployed within minutes of a new fraud pattern being
identified by the fraud operations team, and they have zero cold-start problem
because they do not need training data. The tradeoff is that rules are brittle —
sophisticated fraud rings learn to operate just under a rule's threshold, and a
rules-only system accumulates false positives over time as legitimate customer
behavior increasingly resembles evasion patterns.

## Feature Engineering for the ML Layer

The ML layer typically consumes three families of features: transaction-level
features (amount, merchant category code, time of day, channel), account-level
aggregates computed over rolling windows (transaction count and total spend over
the last 1 hour, 24 hours, and 30 days), and graph-derived features (how many
distinct cards have been used from this device, how many distinct accounts share
this shipping address). Rolling aggregates are the highest-leverage feature
family in practice, because fraud is fundamentally a behavioral anomaly problem
— a single transaction rarely looks fraudulent in isolation, but a burst of
transactions that deviates from an account's established pattern is a strong
signal. Computing these aggregates correctly requires a feature store or
equivalent real-time aggregation layer that can serve consistent values at both
training time and inference time, since a training/serving skew in a rolling
aggregate is one of the most common silent bugs in fraud ML systems.

## Model Choice: Gradient-Boosted Trees

Gradient-boosted decision tree models (XGBoost, LightGraph-style architectures)
remain the dominant choice for tabular fraud classification, ahead of deep
learning, for three practical reasons: they handle the mixed numeric and
categorical feature types common in transaction data without extensive
preprocessing, they train fast enough to support daily or even hourly
retraining as fraud patterns shift, and they produce feature importances (via
SHAP values) that let a fraud analyst understand why a specific transaction was
flagged — a requirement in most regulated markets where an automated decline
must be explainable on request. Deep learning approaches can outperform
gradient-boosted trees on very large datasets with rich sequential behavior, but
the added complexity is rarely justified until the rules-plus-GBDT baseline has
been pushed to its limit and the marginal fraud losses clearly exceed the cost
of the additional model complexity.

## Handling Extreme Class Imbalance

Fraud is rare — often well under 1% of transactions — which makes naive
accuracy a meaningless metric and requires deliberate handling during training.
Common techniques include class weighting (penalizing false negatives on the
fraud class more heavily in the loss function), undersampling the majority
class, and SMOTE-style synthetic oversampling of the minority class, though
class weighting on the original data distribution is generally preferred
because synthetic oversampling can introduce unrealistic feature combinations.
The evaluation metric matters just as much as the training technique: precision
and recall at a fixed operating threshold, or area under the precision-recall
curve, are far more informative than ROC-AUC for a problem this imbalanced,
because ROC-AUC can look deceptively good even when precision at the threshold
the business actually operates at is poor.

## Closing the Loop with Case Management

A fraud model's output is a score, not a final decision — transactions above a
high-confidence threshold are auto-declined, transactions in a middle band are
routed to a human fraud analyst queue, and the analyst's final disposition
(confirmed fraud vs. false positive) is written back as a labeled outcome that
feeds the next model retraining cycle. This feedback loop is what allows the
model to adapt to new fraud typologies without waiting for a full model
redesign, but it only works if the case management system captures the
analyst's decision with low friction and short latency — a labeling pipeline
that takes weeks to surface confirmed outcomes back to the training set means
the model is always learning from stale fraud patterns.
