# Git Hooks

This directory contains git hooks that should be installed in your local `.git/hooks/` directory.

## Automatic Installation

Hooks are automatically installed when you run:

```bash
npm install
# or
npm ci
```

The `prepare` script in `package.json` automatically runs the installation script.

## Manual Installation

If you need to manually install or reinstall the hooks:

```bash
npm run install-hooks
# or
bash scripts/install-hooks.sh
```

## Available Hooks

### pre-commit

This hook runs multiple operations before each commit:

1. **NFD to NFC filename conversion** (Korean filenames)
2. **File synchronization** to target directories (if configured)

**Important:** Git only recognizes files with exact names like `pre-commit`, `post-commit`, etc. Files like `pre-commit-sync` will NOT be automatically executed by Git. The main `pre-commit` hook calls other scripts as needed.

### 1. NFD to NFC Conversion

Automatically converts NFD (Normalization Form Decomposed) Korean filenames to NFC (Normalization Form Composed) before each commit.

**Why is this needed?**

MacOS uses NFD encoding for Korean characters in filenames, while Linux and Windows use NFC. This can cause:
- Duplicate files appearing in git status
- Filename corruption when moving between different OS
- Merge conflicts due to encoding differences

**How it works:**

1. Before each commit, the hook runs `book/slides/nfd2nfc.py`
2. All NFD filenames in `book/slides/` are converted to NFC
3. Converted files are automatically re-staged
4. Commit proceeds with normalized filenames

This ensures that all team members see consistent filenames regardless of their operating system.

### 2. File Synchronization (pre-commit-sync)

Synchronizes committed files to other project directories with automatic string replacements. This is useful for maintaining multiple project variants or training versions.

**Configuration:**

Create a `.sync-target-root-dir-list` file in the project root with target directories (one per line):

```bash
# Example .sync-target-root-dir-list
/Users/username/Projects/aws-genai-caesar
/Users/username/Projects/another-project
```

**How it works:**

1. Reads `.sync-target-root-dir-list` from project root
2. If file doesn't exist, hook exits silently (no error)
3. For each target directory that exists:
   - Copies staged files to the same relative path in target directory
   - Performs string replacements during copy:
     - `ax-on-mastery` → `aws-genai-caesar`
     - `AX on Mastery` → `CAESAR on AWS`
4. Logs all synchronized files to `.synced-files` with timestamps

**Files created/used:**

- `.sync-target-root-dir-list` - List of target directories (git-ignored)
- `.synced-files` - Log of synchronized files with timestamps (git-ignored)

Both files are automatically added to `.gitignore`.

**Manual testing:**

You can test the sync script independently:

```bash
./hooks/pre-commit-sync
```

**Disabling sync:**

Simply remove or rename the `.sync-target-root-dir-list` file. The hook will exit silently if the file doesn't exist.

## How Git Hooks Work

Git recognizes hooks by their **exact filename** in `.git/hooks/`:

- ✅ `.git/hooks/pre-commit` - Git executes this automatically
- ❌ `.git/hooks/pre-commit-sync` - Git does NOT execute this
- ❌ `.git/hooks/pre-commit-anything` - Git does NOT execute this

Only files with exact names (`pre-commit`, `post-commit`, `pre-push`, etc.) are recognized as hooks.

The main `pre-commit` hook can call other scripts (like `pre-commit-sync`) to organize functionality.
