#!/usr/bin/env bash
# Deploy CausalPharm-Sandbox (Web Workbench + Live MCP Server + PDF Exporter) to Google Cloud Run.
# Usage: ./deploy/deploy_cloudrun.sh <GCP_PROJECT_ID> [REGION]
set -euo pipefail

PROJECT_ID="${1:-$(gcloud config get-value project 2>/dev/null || true)}"
REGION="${2:-us-central1}"
SERVICE_NAME="causalpharm-sandbox"

if [[ -z "${PROJECT_ID}" ]]; then
  echo "Usage: $0 <GCP_PROJECT_ID> [REGION]"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
IMAGE="gcr.io/${PROJECT_ID}/${SERVICE_NAME}:latest"

echo "Building container image ${IMAGE} from ${ROOT_DIR}/Dockerfile.cloud..."
gcloud builds submit "${ROOT_DIR}" \
  --project "${PROJECT_ID}" \
  --config /dev/stdin <<EOF
steps:
  - name: 'gcr.io/cloud-builders/docker'
    args: ['build', '-f', 'Dockerfile.cloud', '-t', '${IMAGE}', '.']
images:
  - '${IMAGE}'
EOF

echo "Deploying ${SERVICE_NAME} to Cloud Run (${REGION})..."
gcloud run deploy "${SERVICE_NAME}" \
  --project "${PROJECT_ID}" \
  --image "${IMAGE}" \
  --region "${REGION}" \
  --platform managed \
  --allow-unauthenticated \
  --memory 2Gi \
  --cpu 2 \
  --port 8080

echo "Deployment complete!"
