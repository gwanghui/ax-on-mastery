#!/bin/bash

set -e

# Get the user interface website domain name with CloudFormation name"AxOnMasteryStack".
WEBSITE_URL=$(aws cloudformation describe-stacks --stack-name AxOnMasteryStack --query "Stacks[0].Outputs[?starts_with(OutputKey, 'UserInterfaceDomainName')].OutputValue" --output text) || exit
echo "Website URL for aws-exports.json: $WEBSITE_URL/aws-exports.json"

# Download the file and save it to the specified directory, overwriting if it exists.
#curl -fsSL -H "Cache-Control: no-cache" "${WEBSITE_URL}"/aws-exports.json --output lib/user-interface/react-app/public/aws-exports.json || echo "Failed to download aws-exports.json. {$?}"
curl -fsSL -H "Cache-Control: no-cache" -H "Pragma: no-cache" "${WEBSITE_URL}"/aws-exports.json -w "%{http_code}\n" --output lib/user-interface/react-app/public/aws-exports.json || echo "Failed to download aws-exports.json. {$?}"

# If dist directory exitsts, copy the file to the dist directory.
if [ -d "dist" ]; then
	# Copy the file to the dist directory with overwrite.
  cp lib/user-interface/react-app/public/aws-exports.json lib/user-interface/react-app/dist/aws-exports.json
fi