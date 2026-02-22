# [Rename] Claude Mail Bridge Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use @superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Rename `claude-remote-control` to `claude-mail-bridge` with complete package refactoring, migration to clean worktree, and GitHub open source.

**Architecture:**
1. Create new git worktree (`bridge` branch) sharing .git objects with original repo
2. Migrate only production files (src/, tests/, docs/) to worktree
3. Delete internal docs (bugs/, plans/, archive/, TODO.md, etc.)
4. Rename all references: package name, CLI command, skills, imports, config paths
5. Update .gitignore and README
6. Test all functionality
7. Push to new GitHub repository
8. Archive original repo

**Tech Stack:**
- Python 3.9+
- Git worktrees
- Click CLI framework
- FastMCP
- Claude Code hooks/MCP/skills

---

## Task 1: Pre-commit Snapshot

**Files:**
- Modify: `.` (working tree)

**Step 1: Commit current worktree**

```bash
git add -A
git commit -m "Pre-rename snapshot: save current state"
```

Expected: All changes committed, clean working tree

**Step 2: Verify commit**

```bash
git status
```

Expected: "nothing to commit, working tree clean"

**Step 3: Commit**

```bash
git commit -m "Pre-rename snapshot verified"
```

---

## Task 2: Create Git Worktree

**Files:**
- None (git operation)

**Step 1: Create worktree for bridge branch**

```bash
cd ..
git worktree add -b bridge claude-remote-control claude-mail-bridge
```

Expected: New directory `../claude-mail-bridge/` created

**Step 2: Verify worktree**

```bash
cd ../claude-mail-bridge
git status
```

Expected: On branch `bridge`, same git commits as original

**Step 3: Switch to worktree**

```bash
cd ../claude-mail-bridge
```

---

## Task 3: Migrate Production Files

**Files:**
- Copy: `src/`, `tests/`, `pyproject.toml`, `README.md`, `LICENSE`, `docs/migration-to-v0.4.0.md`, `docs/designs/design_overview.md`
- Create: `src/`, `tests/`, `pyproject.toml`, `README.md`, `LICENSE`, `docs/migration-to-v0.4.0.md`, `docs/designs/design_overview.md`

**Step 1: Create src directory**

```bash
mkdir -p src tests docs/designs docs
```

**Step 2: Copy source files**

```bash
cp -r ../claude-remote-control/src/* src/
cp -r ../claude-remote-control/tests/* tests/
cp ../claude-remote-control/pyproject.toml .
cp ../claude-remote-control/README.md .
cp ../claude-remote-control/LICENSE .
cp -r ../claude-remote-control/docs/migration-to-v0.4.0.md docs/
cp -r ../claude-remote-control/docs/designs/design_overview.md docs/designs/
```

Expected: All production files copied to worktree

**Step 3: Verify structure**

```bash
ls -la src/ tests/ docs/
```

Expected: Correct files present

**Step 4: Initial commit**

```bash
git add -A
git commit -m "chore: migrate production files to worktree"
```

---

## Task 4: Delete Internal Docs

**Files:**
- Delete: `TODO.md`, `claude.md`, `rebuild.sh`, `RELEASE_NOTES_v0.4.0.md`, `docs/bugs/`, `docs/plans`, `docs/archive/`, `docs/plans/2026-02-22-rename-to-claude-mail-bridge-design.md`

**Step 1: Delete internal docs**

```bash
rm -f TODO.md claude.md rebuild.sh RELEASE_NOTES_v0.4.0.md
rm -rf docs/bugs/ docs/plans/ docs/archive/
```

Expected: Internal docs removed

**Step 2: Verify cleanup**

```bash
ls -la docs/
```

Expected: Only migration-to-v0.4.0.md and designs/ remaining

**Step 3: Commit cleanup**

```bash
git add -A
git commit -m "chore: remove internal documentation"
```

---

## Task 5: Update .gitignore

**Files:**
- Modify: `.gitignore`

**Step 1: Add ignores for internal files**

```bash
cat >> .gitignore << 'EOF'

# Internal development files
TODO.md
claude.md
rebuild.sh
RELEASE_NOTES_*.md

# Internal documentation
docs/bugs/
docs/plans/
docs/archive/

# Build artifacts
build/
dist/

# Python cache
__pycache__/
*.py[cod]
*.so
EOF
```

Expected: .gitignore updated with ignore patterns

**Step 2: Verify .gitignore**

```bash
cat .gitignore
```

Expected: New patterns present at end

**Step 3: Commit**

```bash
git add .gitignore
git commit -m "chore: update .gitignore with internal file patterns"
```

---

## Task 6: Rename Package Directory

**Files:**
- Move: `src/claude_remote_control/` → `src/claude_mail_bridge/`

**Step 1: Rename package directory**

```bash
cd src
mv claude_remote_control claude_mail_bridge
cd ..
```

Expected: Package directory renamed

**Step 2: Verify structure**

```bash
ls src/
```

Expected: `claude_mail_bridge/` present, `claude_remote_control/` gone

**Step 3: Test imports (should fail)**

```bash
python -c "from claude_mail_bridge import config"
```

Expected: Error (other files not renamed yet)

**Step 4: Commit**

```bash
git add src/
git commit -m "refactor: rename package directory to claude_mail_bridge"
```

---

## Task 7: Rename Skill Directories

**Files:**
- Move: `src/claude_mail_bridge/assets/skills/claude-remote-control-init/` → `src/claude_mail_bridge/assets/skills/claude-mail-bridge-init/`
- Move: `src/claude_mail_bridge/assets/skills/claude-remote-control-wakeup/` → `src/claude_mail_bridge/assets/skills/claude-mail-bridge-wakeup/`
- Move: `src/claude_mail_bridge/assets/skills/claude-remote-control-team_rules/` → `src/claude_mail_bridge/assets/skills/claude-mail-bridge-team_rules/`

**Step 1: Rename skill directories**

```bash
cd src/claude_mail_bridge/assets/skills
mv claude-remote-control-init claude-mail-bridge-init
mv claude-remote-control-wakeup claude-mail-bridge-wakeup
mv claude-remote-control-team_rules claude-mail-bridge-team_rules
cd ../../../..
```

Expected: Skill directories renamed

**Step 2: Verify structure**

```bash
ls src/claude_mail_bridge/assets/skills/
```

Expected: New names present

**Step 3: Commit**

```bash
git add src/claude_mail_bridge/assets/skills/
git commit -m "refactor: rename skill directories"
```

---

## Task 8: Update pyproject.toml

**Files:**
- Modify: `pyproject.toml`

**Step 1: Update package name**

```bash
# Old: name = "claude-remote-control"
# New: name = "claude-mail-bridge"
```

Edit `pyproject.toml`:
```toml
[project]
name = "claude-mail-bridge"
dynamic = ["version"]
description = "Mail bridge for Claude Code via email"
requires-python = ">=3.9"
```

**Step 2: Update entry point**

```toml
[project.scripts]
claude-mail-bridge = "claude_mail_bridge.cli:main"
```

**Step 3: Verify config**

```bash
cat pyproject.toml | grep -A2 "\[project\]"
```

Expected: Name is `claude-mail-bridge`

**Step 4: Commit**

```bash
git add pyproject.toml
git commit -m "refactor: update package name to claude-mail-bridge"
```

---

## Task 9: Update All Import Statements

**Files:**
- Modify: `src/claude_mail_bridge/**/*.py`, `tests/**/*.py`

**Step 1: Find all files with old import**

```bash
grep -rl "from claude_remote_control" src/ tests/ | head -20
```

Expected: List of files to update

**Step 2: Replace imports in Python files**

```bash
find src tests -name "*.py" -exec sed -i 's/from claude_remote_control/from claude_mail_bridge/g' {} +
find src tests -name "*.py" -exec sed -i 's/import claude_remote_control\.import claude_mail_bridge\./g' {} +
```

Expected: All imports updated

**Step 3: Verify import replacement**

```bash
grep "claude_remote_control" src/ tests/ | grep -v claude_mail_bridge
```

Expected: No results (all replaced)

**Step 4: Commit**

```bash
git add -A
git commit -m "refactor: update all import statements to claude_mail_bridge"
```

---

## Task 10: Update paths.py

**Files:**
- Modify: `src/claude_mail_bridge/paths.py`

**Step 1: Update directory constants**

```python
# Old: CLAUDE_REMOTE_CONTROL_DIR = ".claude-remote-control"
# New: CLAUDE_MAIL_BRIDGE_DIR = ".claude-mail-bridge"
```

**Step 2: Update config file path**

```python
# Old: get_config_path returns ~/.claude-remote-control/config.json
# New: get_config_path returns ~/.claude-mail-bridge/config.json
```

**Step 3: Verify paths**

```bash
python -c "from claude_mail_bridge.paths import CLAUDE_MAIL_BRIDGE_DIR; print(CLAUDE_MAIL_BRIDGE_DIR)"
```

Expected: Output is `.claude-mail-bridge`

**Step 4: Commit**

```bash
git add src/claude_mail_bridge/paths.py
git commit -m "refactor: update config directory to .claude-mail-bridge"
```

---

## Task 11: Update cli.py

**Files:**
- Modify: `src/claude_mail_bridge/cli.py`

**Step 1: Find all CLI command references**

```bash
grep "claude-remote-control" src/claude_mail_bridge/cli.py | grep -v claude_mail_bridge
```

Expected: List of strings to replace

**Step 2: Replace command strings**

```bash
sed -i 's/claude-remote-control/claude-mail-bridge/g' src/claude_mail_bridge/cli.py
sed -i 's/claude_remote_control/claude_mail_bridge/g' src/claude_mail_bridge/cli.py
sed -i 's/claude-remote-control/claude-mail-bridge/g' src/claude_mail_bridge/cli.py
```

**Step 3: Verify replacements**

```bash
grep "claude-remote" src/claude_mail_bridge/cli.py
```

Expected: No results (all replaced)

**Step 4: Commit**

```bash
git add src/claude_mail_bridge/cli.py
git commit -m "refactor: update CLI command name to claude-mail-bridge"
```

---

## Task 12: Update config.py

**Files:**
- Modify: `src/claude_mail_bridge/config.py`

**Step 1: Update config directory references**

```python
# Check for any hardcoded paths
```

**Step 2: Verify no hardcoded old paths**

```bash
grep "claude-remote-control" src/claude_mail_bridge/config.py
```

Expected: No results

**Step 3: Commit (if changes made)**

```bash
git add src/claude_mail_bridge/config.py
git commit -m "refactor: update config.py for new package name"
```

---

## Task 13: Update README.md

**Files:**
- Modify: `README.md`

**Step 1: Replace all project name references**

```bash
# Old: claude-remote-control, CRC
# New: claude-mail-bridge, CMB
```

Edit `README.md`:
- Replace `claude-remote-control` → `claude-mail-bridge`
- Replace `CRC` → `CMB`
- Update title if contains old name

**Step 2: Verify README**

```bash
grep "claude-remote" README.md
grep "CRC" README.md
```

Expected: No old name references

**Step 3: Commit**

```bash
git add README.md
git commit -m "docs: update README for claude-mail-bridge"
```

---

## Task 14: Update DEVELOPMENT.md

**Files:**
- Modify: `DEVELOPMENT.md`

**Step 1: Replace package name references**

```bash
sed -i 's/claude-remote-control/claude-mail-bridge/g' DEVELOPMENT.md
sed -i 's/claude_remote_control/claude_mail_bridge/g' DEVELOPMENT.md
sed -i 's/CRC/CMB/g' DEVELOPMENT.md
```

**Step 2: Verify documentation**

```bash
grep "claude-remote" DEVELOPMENT.md | grep -v claude-mail-bridge
```

Expected: No old references

**Step 3: Commit**

```bash
git add DEVELOPMENT.md
git commit -m "docs: update DEVELOPMENT.md for claude-mail-bridge"
```

---

## Task 15: Update Skill Files

**Files:**
- Modify: `src/claude_mail_bridge/assets/skills/**/*`

**Step 1: Find all skill references**

```bash
grep -r "claude-remote-control" src/claude_mail_bridge/assets/skills/
```

Expected: List of files with old name

**Step 2: Replace skill names**

```bash
find src/claude_mail_bridge/assets/skills -name "*.md" -exec sed -i 's/claude-remote-control/claude-mail-bridge/g' {} +
```

**Step 3: Verify skill names**

```bash
grep "claude-remote" src/claude_mail_bridge/assets/skills/ | grep -v claude-mail-bridge
```

Expected: No old references

**Step 4: Commit**

```bash
git add src/claude_mail_bridge/assets/skills/
git commit -m "refactor: update skill names"
```

---

## Task 16: Final Verification - No Old Name

**Files:**
- None (verification)

**Step 1: Search for any remaining old name references**

```bash
grep -r "claude-remote-control" src/ tests/ docs/ --exclude-dir=.git
```

Expected: No results (all renamed)

**Step 2: If found, create remaining tasks**

If any results found, additional tasks needed to finish cleanup.

**Step 3: Commit (if cleanup needed)**

```bash
git add -A
git commit -m "refactor: remove remaining old name references"
```

---

## Task 17: Test CLI Basic Commands

**Files:**
- Test: `claude-mail-bridge` binary

**Step 1: Install in development mode**

```bash
pip install -e .
```

Expected: Package installed with `claude-mail-bridge` command available

**Step 2: Test CLI help**

```bash
claude-mail-bridge --help
```

Expected: Help text shows `claude-mail-bridge` command

**Step 3: Test status command**

```bash
claude-mail-bridge status
```

Expected: Command executes without error

---

## Task 18: Test Setup Wizard

**Files:**
- Test: `claude-mail-bridge setup`

**Step 1: Run setup in test mode**

```bash
# Note: This is interactive, skip actual setup
claude-mail-bridge setup --help
```

Expected: Setup help shows correct prompts

**Step 2: Verify setup function**

```bash
python -c "from claude_mail_bridge.cli import setup; print(setup.__doc__)"
```

Expected: Setup docstring is present

---

## Task 19: Test Install Plugin

**Files:**
- Test: `claude-mail-bridge install-claude-plugin`

**Step 1: Test install help**

```bash
claude-mail-bridge install-claude-plugin --help
```

Expected: Help shows install command

**Step 2: Verify install function**

```bash
python -c "from claude_mail_bridge.cli import install_claude_plugin_command; print(install_claude_plugin_command.__doc__)"
```

Expected: Install function is present

---

## Task 20: Initialize New Git Repository

**Files:**
- Modify: `.` (worktree root)

**Step 1: Initialize new git repo**

```bash
cd ../claude-mail-bridge
git init
```

Expected: New `.git` directory created

**Step 2: Verify git status**

```bash
git status
```

Expected: All files shown as untracked

**Step 3: Add all files**

```bash
git add -A
```

Expected: All files staged

**Step 4: Initial commit**

```bash
git commit -m "Initial release: claude-mail-bridge v1.0.0

Claude Mail Bridge v1.0.0
- Email-based communication for Claude Code
- Presence management (online/away)
- Team member management
- MCP servers for presence/email/team
- Skills for behavior guidance"
```

Expected: Commit created with hash

---

## Task 21: Create config.example.json

**Files:**
- Create: `config.example.json`

**Step 1: Copy and update config example**

```bash
cp ../claude-remote-control/config.example.json .
```

**Step 2: Update example with new name**

Edit `config.example.json` - update directory names if any

**Step 3: Commit**

```bash
git add config.example.json
git commit -m "docs: add config.example.json"
```

---

## Task 22: Final Review Before Push

**Files:**
- None (review)

**Step 1: Check for any sensitive information**

```bash
# Check config files for hardcoded credentials
grep -r "password.*=" src/
grep -r "@.*\.com" tests/ | grep -v example
```

Expected: No hardcoded credentials

**Step 2: Verify all tests would pass**

```bash
pytest --collect-only 2>/dev/null | grep -E "(test session|collected)"
```

Expected: Tests can be collected

**Step 3: Verify README is complete**

```bash
cat README.md | head -30
```

Expected: README has proper title, install instructions

---

## Task 23: Push to GitHub

**Files:**
- None (git operation)

**Step 1: Add GitHub remote**

```bash
# Replace YOUR_USERNAME with actual username
git remote add origin git@github.com:YOUR_USERNAME/claude-mail-bridge.git
```

Expected: Remote added

**Step 2: Push to main branch**

```bash
git push -u origin main
```

Expected: Code pushed to GitHub

**Step 3: Verify on GitHub**

Expected: Repository created at github.com/YOUR_USERNAME/claude-mail-bridge

---

## Task 24: Archive Original Repository

**Files:**
- Modify: `../claude-remote-control` (original repo)

**Step 1: Switch to original repo**

```bash
cd ../claude-remote-control
```

**Step 2: Create final tag**

```bash
git tag -a v0.5.0-final -m "Final release before rename to claude-mail-bridge

This is the final release of claude-remote-control
before being renamed to claude-mail-bridge.
All future development will continue in:
https://github.com/YOUR_USERNAME/claude-mail-bridge"
```

Expected: Tag created

**Step 3: Push tag to Gitea**

```bash
git push origin v0.5.0-final
```

Expected: Tag pushed to remote

**Step 4: Update README in original (optional)**

Add note pointing to new repository

---

## Remember

- Always verify after each rename operation
- Use grep to find missed references
- Commit frequently (after each task or group)
- Test incrementally - don't wait until all renames
- New git repo is independent - no connection to original after push
