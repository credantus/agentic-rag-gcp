variable "project_id" {
  description = "GCP project ID to deploy into."
  type        = string
}

variable "region" {
  description = "GCP region for Artifact Registry and Cloud Run."
  type        = string
  default     = "us-central1"
}

variable "service_name" {
  description = "Name of the Cloud Run v2 service."
  type        = string
  default     = "agentic-rag-gcp"
}

variable "repository_id" {
  description = "Artifact Registry Docker repository ID."
  type        = string
  default     = "agentic-rag-gcp"
}

variable "image_tag" {
  description = "Container image tag to deploy, e.g. 'latest' or a git SHA."
  type        = string
  default     = "latest"
}

variable "gemini_api_key" {
  description = "Gemini API key, stored in Secret Manager. Get a free key at https://aistudio.google.com/apikey."
  type        = string
  sensitive   = true
}

variable "min_instance_count" {
  description = "Minimum Cloud Run instances (0 allows scale-to-zero)."
  type        = number
  default     = 0
}

variable "max_instance_count" {
  description = "Maximum Cloud Run instances."
  type        = number
  default     = 3
}

variable "cpu_limit" {
  description = "CPU limit per container instance."
  type        = string
  default     = "1"
}

variable "memory_limit" {
  description = "Memory limit per container instance."
  type        = string
  default     = "512Mi"
}

variable "allow_unauthenticated" {
  description = "Allow public unauthenticated access to the Cloud Run service."
  type        = bool
  default     = true
}
