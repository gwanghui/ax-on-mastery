#!/bin/bash

# Clean up CDK build artifacts
echo "Cleaning up CDK build artifacts..."

# Remove genai_core directory created during Docker volume mount
if [ -d "src/lambda/model-interfaces/langchain/functions/request-handler/genai_core" ]; then
    echo "Removing request-handler/genai_core directory..."
    rm -rf src/lambda/model-interfaces/langchain/functions/request-handler/genai_core
    echo "✓ Removed request-handler/genai_core"
else
    echo "✓ request-handler/genai_core already clean"
fi

# Add more cleanup tasks here if needed in the future

echo "Build artifacts cleanup completed!"
