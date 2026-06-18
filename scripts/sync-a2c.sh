#!/bin/bash

# Sync files from a source directory to a target directory with string replacements
# This is a standalone script version of the pre-commit-sync hook logic
#
# Usage: ./sync-a2c.sh --source-dir <directory> --target-dir <directory>
#
# The script will:
# 1. Find all Git-tracked files in the source directory (excluding symbolic links and .gitignore patterns)
# 2. Sync them to the specified target directory
# 3. Apply string replacements during sync (text files only)

set -e  # Exit on any error

SYNCED_FILES_LOG=".synced-files"
PROJECT_ROOT=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
CURRENT_DIR=$(pwd)

# Initialize variables
SOURCE_DIR=""
TARGET_DIR=""

# ============================================================================
# Parse command line arguments
# ============================================================================

while [[ $# -gt 0 ]]; do
    case $1 in
        --source-dir)
            SOURCE_DIR="$2"
            shift 2
            ;;
        --target-dir)
            TARGET_DIR="$2"
            shift 2
            ;;
        *)
            echo "Error: Unknown argument: $1"
            echo ""
            echo "Usage: $0 --source-dir <directory> --target-dir <directory>"
            echo ""
            echo "Options:"
            echo "  --source-dir <directory>  Source directory to sync (relative or absolute path)"
            echo "  --target-dir <directory>  Target directory to sync to (relative or absolute path)"
            echo ""
            echo "Example:"
            echo "  $0 --source-dir src --target-dir ../caesar-project/src"
            echo "  $0 --source-dir /path/to/src --target-dir /path/to/target/src"
            echo ""
            echo "Notes:"
            echo "  - Relative paths are resolved from the current working directory"
            echo "  - Source directory must be within a git repository"
            echo "  - Target directory can be anywhere (will be created if it doesn't exist)"
            exit 1
            ;;
    esac
done

# ============================================================================
# Validate arguments
# ============================================================================

if [ -z "$SOURCE_DIR" ]; then
    echo "Error: --source-dir is required"
    echo ""
    echo "Usage: $0 --source-dir <directory> --target-dir <directory>"
    exit 1
fi

if [ -z "$TARGET_DIR" ]; then
    echo "Error: --target-dir is required"
    echo ""
    echo "Usage: $0 --source-dir <directory> --target-dir <directory>"
    exit 1
fi

# ============================================================================
# Convert relative paths to absolute paths
# ============================================================================

# Convert SOURCE_DIR to absolute path (relative to current directory)
if [[ "$SOURCE_DIR" != /* ]]; then
    SOURCE_DIR="$CURRENT_DIR/$SOURCE_DIR"
fi

# Convert TARGET_DIR to absolute path (relative to current directory)
if [[ "$TARGET_DIR" != /* ]]; then
    TARGET_DIR="$CURRENT_DIR/$TARGET_DIR"
fi

# Normalize paths (resolve . and ..)
SOURCE_DIR=$(cd "$SOURCE_DIR" 2>/dev/null && pwd || echo "$SOURCE_DIR")
TARGET_DIR=$(mkdir -p "$TARGET_DIR" && cd "$TARGET_DIR" && pwd)

# Check if source directory exists
if [ ! -d "$SOURCE_DIR" ]; then
    echo "Error: Source directory does not exist: $SOURCE_DIR"
    exit 1
fi

echo "=== File Synchronization (AX to CAESAR) ==="
echo "Source directory: $SOURCE_DIR"
echo "Target directory: $TARGET_DIR"
echo ""

# ============================================================================
# Find all files in source directory (only Git-tracked files)
# ============================================================================

echo "Finding Git-tracked files in source directory..."

# Calculate relative path from project root to source directory
if [[ "$SOURCE_DIR" == "$PROJECT_ROOT"* ]]; then
    source_rel_path="${SOURCE_DIR#$PROJECT_ROOT/}"
    # If source_rel_path is empty, it means SOURCE_DIR == PROJECT_ROOT
    if [ -z "$source_rel_path" ]; then
        source_rel_path="."
    fi
else
    echo "Error: Source directory must be within the git repository"
    echo "  Project root: $PROJECT_ROOT"
    echo "  Source directory: $SOURCE_DIR"
    exit 1
fi

# Use git ls-files to get only Git-tracked files in the source directory
# This automatically excludes:
# - Files matching .gitignore patterns (node_modules, build/, .env, etc.)
# - Untracked files
# - Files in .git directory
cd "$PROJECT_ROOT" || exit 1
SOURCE_FILES=$(git ls-files "$source_rel_path")

if [ -z "$SOURCE_FILES" ]; then
    echo "No Git-tracked files found in source directory"
    exit 0
fi

# Filter out symbolic links
FILTERED_FILES=""
while IFS= read -r file; do
    full_path="$PROJECT_ROOT/$file"
    if [ -f "$full_path" ] && [ ! -L "$full_path" ]; then
        if [ -z "$FILTERED_FILES" ]; then
            FILTERED_FILES="$file"
        else
            FILTERED_FILES="$FILTERED_FILES"$'\n'"$file"
        fi
    fi
done <<< "$SOURCE_FILES"

SOURCE_FILES="$FILTERED_FILES"

if [ -z "$SOURCE_FILES" ]; then
    echo "No files to sync (after filtering symbolic links)"
    exit 0
fi

FILE_COUNT=$(echo "$SOURCE_FILES" | wc -l | xargs)
echo "Found $FILE_COUNT Git-tracked file(s) to sync"
echo "  (Excluding: .gitignore patterns, untracked files, symbolic links)"
echo ""

# ============================================================================
# Sync files to target directory
# ============================================================================

echo "Syncing files..."
echo ""

# Initialize sync counter
SYNC_COUNT=0

# Process each file (these are relative paths from project root)
while IFS= read -r file; do
    full_path="$PROJECT_ROOT/$file"

    # Skip if file doesn't exist (shouldn't happen, but just in case)
    if [ ! -f "$full_path" ]; then
        continue
    fi

    # Calculate relative path from source directory
    # file is already relative to project root, e.g., "src/foo/bar.txt"
    # We want to strip the source_rel_path prefix
    if [ "$source_rel_path" = "." ]; then
        relative_file="$file"
    else
        relative_file="${file#$source_rel_path/}"
    fi

    # Determine target file path
    target_file="$TARGET_DIR/$relative_file"
    target_file_dir=$(dirname "$target_file")

    # Create target directory if it doesn't exist
    mkdir -p "$target_file_dir"

    # Check if file is text or binary
    # Use file command to detect MIME type
    mime_type=$(file --brief --mime-type "$full_path")

    # Check if it's a text file
    if [[ "$mime_type" == text/* ]] || [[ "$mime_type" == application/json ]] || [[ "$mime_type" == application/xml ]] || [[ "$mime_type" == application/javascript ]]; then
        # Text file: perform string replacements
        sed -e 's/ax-on-mastery/aws-genai-caesar/g' \
            -e 's/axonmastery/awsgenaicaesar/g' \
            -e 's/AX on Mastery/CAESAR on AWS/g' \
            -e 's/AxOnMaster/AwsGenAICaesar/g' \
            -e 's/samsung-sds-aws-logo.png/default-logo.png/g' \
            "$full_path" > "$target_file" 2>/dev/null

        if [ $? -eq 0 ]; then
            echo "  ✓ Synced (text): $relative_file"
            # Log synced file with timestamp
            echo "$(date '+%Y-%m-%d %H:%M:%S') | $relative_file -> $target_file" >> "$PROJECT_ROOT/$SYNCED_FILES_LOG"
            SYNC_COUNT=$((SYNC_COUNT + 1))
        else
            echo "  ⚠ Warning: Failed to process text file, copying as-is: $relative_file"
            # Fallback to simple copy
            cp "$full_path" "$target_file"
            if [ $? -eq 0 ]; then
                SYNC_COUNT=$((SYNC_COUNT + 1))
            fi
        fi
    else
        # Binary file: just copy without replacements
        cp "$full_path" "$target_file"
        if [ $? -eq 0 ]; then
            echo "  ✓ Synced (binary): $relative_file"
            # Log synced file with timestamp
            echo "$(date '+%Y-%m-%d %H:%M:%S') | $relative_file -> $target_file (binary)" >> "$PROJECT_ROOT/$SYNCED_FILES_LOG"
            SYNC_COUNT=$((SYNC_COUNT + 1))
        else
            echo "  ✗ Failed to sync: $relative_file"
        fi
    fi
done <<< "$SOURCE_FILES"

# ============================================================================
# Summary
# ============================================================================

echo ""
echo "=== Synchronization Summary ==="
echo "Source directory: $SOURCE_DIR"
echo "Target directory: $TARGET_DIR"
echo "Files synced: $SYNC_COUNT / $FILE_COUNT"
echo ""

if [ $SYNC_COUNT -gt 0 ]; then
    echo "✓ File synchronization completed successfully"
else
    echo "⚠ No files were synced"
fi

exit 0