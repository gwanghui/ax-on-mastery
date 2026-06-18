#!/bin/bash
# Package math_agent for AgentCore deployment (source-only)
# CAESAR's CodeBuild installs dependencies with Linux ARM64 binaries.
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
ZIP_FILE="math_agent_${TIMESTAMP}.zip"

echo "================================================"
echo "Math Agent (Strands) - Source Package Builder"
echo "================================================"

echo ""
echo "Validating required files..."
for f in agent.py requirements.txt; do
    [ ! -f "$f" ] && echo "❌ Missing: $f" && exit 1
    echo "✓ $f"
done

echo ""
echo "Creating package..."
zip -r "${ZIP_FILE}" \
    agent.py \
    requirements.txt \
    -x "*.pyc" "__pycache__/*" ".DS_Store"

echo ""
echo "================================================"
echo "✅ Package ready!"
echo "================================================"
echo "📦 Package: ${ZIP_FILE}"
echo "📊 Size: $(du -h "${ZIP_FILE}" | cut -f1)"
echo ""
echo "DEPLOYMENT:"
echo "  1. Upload ZIP to AX-ON-MASTERY > Agents > Deploy"
echo "  2. Agent Name: math_agent"
echo "  3. CodeBuild will install dependencies automatically"
echo ""
echo "================================================"
echo "AGENT DESCRIPTION (배포 시 복사하세요):"
echo "================================================"
echo ""
echo "Solve mathematical problems with high precision using calculator and equation solver tools. Handles arithmetic operations, algebraic equations, calculus, and mathematical analysis. Verifies all solutions for accuracy. Use for any mathematical calculations, equation solving, or numerical analysis tasks."
echo ""
