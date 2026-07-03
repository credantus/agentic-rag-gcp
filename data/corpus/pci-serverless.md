# PCI-DSS in Serverless Architectures

Serverless compute — managed functions, managed containers, and fully managed
API gateways — is an attractive foundation for fintech workloads because the
cloud provider absorbs patching and host-level hardening, but it does not
automatically grant PCI-DSS compliance. PCI-DSS is a set of requirements about
how cardholder data is stored, transmitted, and processed, and those
requirements apply regardless of whether the compute layer is a virtual machine
or a managed function; the serverless model changes *where* the compliance
burden sits, not whether it exists.

## Scope Reduction as the First Strategy

The single highest-leverage PCI-DSS strategy in a serverless architecture is
reducing scope: the fewer components that touch raw cardholder data (the
primary account number, CVV, full magnetic stripe or chip data), the smaller
the set of systems subject to the full PCI-DSS control set. The most common
scope-reduction pattern is tokenization at the edge — card data is sent
directly from the client to a PCI-compliant payment processor's hosted field or
tokenization endpoint, and the application backend only ever handles an opaque
token, never the raw PAN. This means the serverless functions that implement
business logic (installment calculation, risk scoring, order processing)
operate entirely outside of PCI scope, because they never receive, process, or
store actual cardholder data — they only reference a token that is meaningless
outside the processor's own systems.

## Network Isolation for In-Scope Functions

For the narrow set of functions that remain in scope — typically a thin proxy
layer that must at some point touch a raw PAN before tokenizing it — network
isolation still applies even though there is no traditional host to firewall.
Managed function platforms support deploying into a private network with no
public ingress, restricting egress to an explicit allow-list of destinations
(the payment processor's API, and nothing else), and disabling any default
platform-level logging that might otherwise capture request or response bodies
containing cardholder data. PCI-DSS requires network segmentation between
in-scope and out-of-scope systems, and in a serverless environment this
segmentation is expressed through IAM boundaries and virtual network
configuration rather than physical or traditional VLAN separation, but the
control objective — in-scope systems cannot be reached from arbitrary
out-of-scope code — is identical.

## Secrets and Key Management

Serverless functions must never hold long-lived credentials or encryption keys
in environment variables or deployment packages; PCI-DSS requires strong
cryptographic key management, and the practical implementation in a serverless
architecture is a managed secrets service (a cloud KMS or secrets manager) that
the function calls at invocation time to fetch short-lived credentials, with
the underlying keys never leaving the managed service in plaintext. Field-level
encryption of any sensitive data that must be stored — even tokenized data
sometimes carries indirect sensitivity — should use envelope encryption, where
a data encryption key wraps the actual payload and is itself wrapped by a
KMS-managed key, so that key rotation only requires re-wrapping the small data
encryption keys rather than re-encrypting the entire dataset.

## Logging Without Leaking Cardholder Data

PCI-DSS requires extensive audit logging of access to cardholder data, which
creates a tension in serverless environments where platform-level request
logging is often enabled by default and can inadvertently capture full request
bodies, including any raw PAN that reaches an in-scope function before
tokenization. Compliant logging practice requires explicit redaction at the
application layer before anything is written to logs — masking all but the
last four digits of a PAN, never logging CVV under any circumstance, and
structuring log statements so that a developer cannot accidentally log a raw
request object that happens to contain sensitive fields. Centralized log
aggregation from serverless functions should itself be treated as an in-scope
system if there is any chance cardholder data reaches it, which is why
redaction at the source, before the log line leaves the function, is
preferred over trying to scrub data after it has already been centrally
aggregated.

## Shared Responsibility and Continuous Validation

Adopting serverless compute shifts infrastructure-level PCI controls (patching,
host hardening, physical security) to the cloud provider, who maintains their
own PCI-DSS Attestation of Compliance covering the underlying platform, but
application-level controls — access control, secure coding, tokenization
correctness, logging hygiene — remain squarely the responsibility of the team
building on top of that platform. Because serverless deployments change
frequently (functions are redeployed far more often than traditional servers
are re-provisioned), continuous validation matters more than point-in-time
audits: automated scanning of every deployment for accidental secrets in code,
IAM policies that grant broader access than intended, and dependency
vulnerabilities should run in the CI/CD pipeline itself, so that a compliance
regression is caught before it reaches production rather than at the next
annual assessment.
