#!/bin/bash
set -e

# Set the first argument as flag to build the UI.
# If not set, then default to true.
BUILD_UI=${1:-true}
NPM_CI=${2:-false}

# Execute npm build inside the directory of "lib/user-interface/react-app".
cd lib/user-interface/react-app || exit

if [ "$NPM_CI" == "true" ]; then
  npm ci || npm install
fi

# If BUILD_UI is true, then build the UI.
if [ "$BUILD_UI" == "true" ]; then
  npm run build
else
  echo "BUILD_UI is not set. Skipping UI rebuild but checking the existence of dist directory..."
  # If dist directory does not exist, then exit.
  if [ ! -d "dist" ]; then
    echo "Set with BUILD_UI false but dist directory does not exist. Fallback to rebuilding..."
    npm run build
  else
    echo "dist directory exists. Skipping UI rebuild..."
  fi
fi

# Get S3 bucket name with name starting with "axonmasterystack-userinterfacewebsitebucket" and tag "aws:cloudformation:stack-name=AxOnMasteryStack".
export UI_BUCKET_NAME=$(aws s3api list-buckets --query "Buckets[?starts_with(Name, 'axonmasterystack-userinterfacewebsitebucket')].Name | [0]" --output text) || exit
echo "Using UI_BUCKET_NAME: $UI_BUCKET_NAME"

# If UI_BUCKET_NAME is empty or None, then exit.
if [ -z "$UI_BUCKET_NAME" ] || [ "$UI_BUCKET_NAME" == "None" ]; then
  echo "UI_BUCKET_NAME is empty or None. Exiting..."
  exit 1
fi

# Copy the build dist files to the S3 bucket.
#aws s3 cp dist s3://"${UI_BUCKET_NAME}"/ --recursive --include "*"
# (2025-03-13) Change to sync command.
#aws s3 sync dist s3://"${UI_BUCKET_NAME}" --delete

# Return to the previous directory.
cd - || exit
