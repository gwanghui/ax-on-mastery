#!/bin/bash
# Package agentic_rag for AgentCore deployment (source-only)
# CAESAR's CodeBuild installs dependencies with Linux ARM64 binaries.
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
ZIP_FILE="agentic_rag_${TIMESTAMP}.zip"

echo "================================================"
echo "Agentic RAG - Source Package Builder"
echo "================================================"

echo ""
echo "Validating required files..."
for f in agent.py requirements.txt; do
    [ ! -f "$f" ] && echo "❌ Missing: $f" && exit 1
    echo "✓ $f"
done
[ ! -d "rag_lite" ] && echo "❌ Missing: rag_lite/" && exit 1
echo "✓ rag_lite/"

echo ""
echo "Creating package..."
zip -r "${ZIP_FILE}" \
    agent.py \
    requirements.txt \
    rag_lite/ \
    -x "*.pyc" "__pycache__/*" ".DS_Store" "*.egg-info/*"

echo ""
echo "================================================"
echo "✅ Package ready!"
echo "================================================"
echo "📦 Package: ${ZIP_FILE}"
echo "📊 Size: $(du -h "${ZIP_FILE}" | cut -f1)"
echo ""
echo "DEPLOYMENT:"
echo "  1. Upload ZIP to AX-ON-MASTERY > Agents > Deploy"
echo "  2. Agent Name: agentic_rag"
echo "  3. CodeBuild will install dependencies automatically"
echo ""
echo "================================================"
echo "AGENT DESCRIPTION (배포 시 복사하세요):"
echo "================================================"
echo ""
echo "Search and analyze documents in workspace using RAG (Retrieval Augmented Generation). Answers questions about uploaded documents including financial products, policies, contracts, reports, and other workspace content. Provides accurate answers with source citations from user documents. Use for queries about specific information in user-uploaded documents."
echo ""
