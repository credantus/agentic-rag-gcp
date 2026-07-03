# Biometric Scoring Patterns for KYC

Know Your Customer (KYC) onboarding in fintech increasingly relies on biometric
scoring to verify that an applicant is a real, present, unique human who matches
the identity document they submitted. A biometric scoring pipeline typically
combines three independent signals: liveness detection, face match, and OCR-based
document verification. Each signal produces its own confidence score, and a final
decision engine fuses them into a single risk band (approve, review, reject).

## Liveness Detection

Liveness detection answers a narrow but critical question: is the selfie being
captured from a live human being in front of the camera right now, or is it a
replay attack (a printed photo, a video on a second screen, or a deepfake)?
Passive liveness models analyze a single frame or short burst using texture,
depth-from-shading, and micro-motion cues, and they are the most common choice
for mobile onboarding because they do not add friction. Active liveness asks the
user to perform a challenge — blink, turn their head, or read a randomized digit
sequence out loud — which raises assurance at the cost of a few extra seconds and
a small but real drop-off in conversion. A well-tuned pipeline defaults to
passive liveness and escalates to an active challenge only when the passive score
falls into an ambiguous band, which keeps friction low for the vast majority of
legitimate users while still catching presentation attacks.

## Face Match

Once liveness is established, the selfie is compared against the photo embedded
in the identity document using a face recognition model that outputs a similarity
score, usually cosine similarity between two embedding vectors. Thresholds are
never fixed globally: they are calibrated per document type and per image quality
bucket, because a blurry passport scan and a crisp national ID card produce
embeddings with different noise characteristics. Teams typically report the false
match rate (FMR) and false non-match rate (FNMR) at each threshold and pick an
operating point on the ROC curve that matches the risk appetite of the product —
a high-value wire transfer product tolerates more friction (higher threshold,
more manual review) than a low-limit prepaid card. It is standard practice to
log the raw similarity score, not just the pass/fail decision, so that
thresholds can be re-tuned later without re-running the biometric match.

## OCR and Document Verification

The third leg of the pipeline extracts structured fields — name, date of birth,
document number, expiry date — from the identity document image using OCR, and
cross-checks them against both the MRZ (machine-readable zone, when present) and
any data the user typed into the application form. Discrepancies between OCR
output and self-reported data are a strong fraud signal on their own, independent
of the biometric match. Modern pipelines also run document authenticity checks:
hologram detection, font consistency, and tamper detection on the image itself,
since a well-forged document can pass a naive OCR check while still being fake.
OCR confidence per field should be surfaced to the decision engine separately
from the face match score, because a low-confidence OCR read on the date of
birth should not silently degrade an otherwise strong biometric match — it
should trigger a targeted re-check of that one field instead.

## Fusing Scores into a Decision

The final decision engine combines liveness score, face match score, and OCR
confidence into a single risk band rather than applying a hard AND across three
independent thresholds, because naive AND logic multiplies false rejection rates
and creates a poor onboarding experience for legitimate customers who simply had
a slightly worse photo. A common pattern is a weighted score with per-signal
floors: no single signal can be catastrophically bad, but a strong result on two
signals can compensate for a borderline result on the third. Applicants who fall
into the ambiguous middle band are routed to manual review rather than an
automatic reject, and the manual review outcome is fed back into the scoring
model as labeled training data, which is what allows the thresholds to improve
over time instead of staying static.

## Operational Considerations

Biometric pipelines must be versioned end to end: the face match model version,
the liveness model version, and the threshold configuration should all be
recorded on every decision so that a later audit or dispute can reconstruct
exactly which model and which threshold produced a given outcome. This also
enables safe rollout of a new model version behind a shadow-mode flag, where the
new model scores every request but its output is only logged, not acted upon,
until its precision and recall have been validated against the live model over a
statistically meaningful sample. Data retention for biometric templates is a
regulatory-sensitive area — several jurisdictions require that raw selfie images
be deleted after a bounded retention window while only the derived embedding (or
nothing at all) is retained, so the pipeline's storage layer must support
per-field retention policies rather than a single blanket TTL.
