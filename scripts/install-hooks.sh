#!/bin/bash

# Install git hooks from the repository to .git/hooks directory
# This script should be run after cloning the repository

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOOKS_SOURCE="$REPO_ROOT/hooks"
HOOKS_TARGET="$REPO_ROOT/.git/hooks"

echo "Installing git hooks..."

# Check if .git directory exists
if [ ! -d "$REPO_ROOT/.git" ]; then
    echo "Error: .git directory not found. Are you in a git repository?"
    exit 1
fi

# Check if hooks source directory exists
if [ ! -d "$HOOKS_SOURCE" ]; then
    echo "Error: hooks directory not found at $HOOKS_SOURCE"
    exit 1
fi

# Create .git/hooks directory if it doesn't exist
mkdir -p "$HOOKS_TARGET"

# Copy all hooks from hooks/ to .git/hooks/
for hook in "$HOOKS_SOURCE"/*; do
    if [ -f "$hook" ]; then
        hook_name=$(basename "$hook")
        cp "$hook" "$HOOKS_TARGET/$hook_name"
        chmod +x "$HOOKS_TARGET/$hook_name"
        echo "Installed: $hook_name"
    fi
done

echo "Git hooks installed successfully!"
echo ""
echo "Installed hooks:"
ls -1 "$HOOKS_TARGET" | grep -v ".sample"
echo ""
echo "Note: Hooks overview"
echo "  - pre-commit: Runs NFD2NFC conversion and file sync before commits"
echo "  - post-merge: Runs file sync after merge operations"
