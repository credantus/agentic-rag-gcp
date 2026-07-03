# Terraform — Cloud Run deployment

Provisions the production infrastructure for `agentic-rag-gcp` on Google Cloud:

- **Artifact Registry** (Docker repo) to host the container image.
- **Secret Manager** secret for `GEMINI_API_KEY`, injected into the container as an env var.
- A dedicated **service account** with only `secretmanager.secretAccessor` on that one secret.
- **Cloud Run v2** service running the FastAPI app, scale-to-zero by default.

This is **not** applied in CI — it's meant to be run manually/locally against your own GCP project.

## Prerequisites

- [Terraform](https://developer.hashicorp.com/terraform/downloads) >= 1.5
- A GCP project with billing enabled
- `gcloud auth application-default login` (or a service account key) so Terraform can authenticate
- A [Gemini API key](https://aistudio.google.com/apikey) (free tier available)

## Usage

```bash
cd terraform

terraform init

terraform plan \
  -var="project_id=YOUR_GCP_PROJECT_ID" \
  -var="gemini_api_key=YOUR_GEMINI_API_KEY"

terraform apply \
  -var="project_id=YOUR_GCP_PROJECT_ID" \
  -var="gemini_api_key=YOUR_GEMINI_API_KEY"
```

Or create a `terraform.tfvars` (git-ignored) instead of passing `-var` flags:

```hcl
project_id     = "your-gcp-project-id"
gemini_api_key = "your-gemini-api-key"
region         = "us-central1"
```

## Building and pushing the image

Terraform provisions the Artifact Registry repo and the Cloud Run service, but does **not**
build/push the image (kept out of `terraform apply` on purpose — build is a CI/CD concern).

```bash
REGION=us-central1
PROJECT_ID=your-gcp-project-id
REPO=agentic-rag-gcp

gcloud auth configure-docker ${REGION}-docker.pkg.dev

docker build -t ${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/agentic-rag-gcp:latest .
docker push ${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/agentic-rag-gcp:latest
```

The first `terraform apply` will fail to deploy a revision if the image doesn't exist yet in
Artifact Registry — push the image first, then apply (or apply once to create the repo, push,
then apply again to roll out the service).

## Variables

| Name | Description | Default |
|---|---|---|
| `project_id` | GCP project ID | *(required)* |
| `region` | GCP region | `us-central1` |
| `service_name` | Cloud Run service name | `agentic-rag-gcp` |
| `repository_id` | Artifact Registry repo ID | `agentic-rag-gcp` |
| `image_tag` | Image tag to deploy | `latest` |
| `gemini_api_key` | Gemini API key (sensitive) | *(required)* |
| `min_instance_count` | Min Cloud Run instances | `0` |
| `max_instance_count` | Max Cloud Run instances | `3` |
| `cpu_limit` | CPU per instance | `1` |
| `memory_limit` | Memory per instance | `512Mi` |
| `allow_unauthenticated` | Public access via `roles/run.invoker` on `allUsers` | `true` |

## Teardown

```bash
terraform destroy -var="project_id=YOUR_GCP_PROJECT_ID" -var="gemini_api_key=YOUR_GEMINI_API_KEY"
```

## Notes for production

See the main [README §Production path](../README.md#7-production-path) for what changes at
scale (private ingress + IAP, VPC connector, Vertex AI Vector Search instead of FAISS, etc).
