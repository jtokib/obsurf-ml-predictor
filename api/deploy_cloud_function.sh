#!/bin/bash

# Deploy Surf Predictor Cloud Function
# This script deploys the surf prediction function to Google Cloud Functions

PROJECT_ID="jtokib"
FUNCTION_NAME="surf-predictor"
REGION="us-central1"
SOURCE_DIR="./surf_predictor_function"

echo "Deploying surf predictor Cloud Function..."
echo "Project: $PROJECT_ID"
echo "Function: $FUNCTION_NAME"
echo "Region: $REGION"

# Deploy the function
gcloud functions deploy $FUNCTION_NAME \
  --gen2 \
  --runtime=python311 \
  --region=$REGION \
  --source=$SOURCE_DIR \
  --entry-point=surf_predictor \
  --trigger-http \
  --allow-unauthenticated \
  --memory=512MB \
  --timeout=60s \
  --set-env-vars="PROJECT_ID=$PROJECT_ID" \
  --project=$PROJECT_ID

echo ""
echo "Deployment complete!"
echo ""
echo "Function URL will be displayed above."
echo "Test the function with:"
echo "curl -X POST https://$REGION-$PROJECT_ID.cloudfunctions.net/$FUNCTION_NAME/predict"
echo ""
echo "For obsf.surf integration, use the base URL:"
echo "https://$REGION-$PROJECT_ID.cloudfunctions.net/$FUNCTION_NAME"