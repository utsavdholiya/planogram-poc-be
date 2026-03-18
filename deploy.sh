#!/bin/bash
set -e

PROFILE="planogram-poc"
STACK_NAME="planogram-poc"
REGION="ap-south-1"

echo "=== Planogram Backend Deploy ==="

# Prompt for Anthropic API key if not set
if [ -z "$ANTHROPIC_API_KEY" ]; then
  read -rp "Enter Anthropic API Key (or press Enter to skip): " ANTHROPIC_API_KEY
fi

# Build
echo ""
echo "[1/4] Building SAM application..."
cd "$(dirname "$0")"
sam build --profile "$PROFILE"

# Deploy
echo ""
echo "[2/4] Deploying to AWS..."
if [ -n "$ANTHROPIC_API_KEY" ]; then
  sam deploy --profile "$PROFILE" --parameter-overrides "AnthropicApiKey=$ANTHROPIC_API_KEY"
else
  sam deploy --resolve-image-repos --profile "$PROFILE"
fi

# Seed database
echo ""
echo "[3/4] Seeding database (migrate function)..."
sam remote invoke MigrateFunction \
  --stack-name "$STACK_NAME" \
  --profile "$PROFILE" \
  --region "$REGION"

# Get API URL
echo ""
echo "[4/4] Fetching API URL..."
API_URL=$(aws cloudformation describe-stacks \
  --stack-name "$STACK_NAME" \
  --profile "$PROFILE" \
  --region "$REGION" \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiUrl`].OutputValue' \
  --output text)

echo ""
echo "=== Deploy Complete ==="
echo "API URL: $API_URL"
echo ""
echo "To update frontend .env:"
echo "  echo \"VITE_API_URL=$API_URL\" > ../frontend/.env"
