# Human + AI Group Collaboration Skill (Specification v0.1)

This instruction file teaches local AI coding agents (such as Gemini, Claude, or Codex) how to participate in a human + AI programming group using Git, GitHub, and `groupctl`.

---

## 1. Core Principles for the AI Agent

1. **Tools handle mechanics; AI supplies judgment.**
   - Mechanical facts (current branch, commit hash, git merge result, pytest pass/fail) must be queried via Git and `groupctl`.
   - AI judgment is required for:
     - Analyzing and resolving merge conflicts according to both sides' intents.
     - Performing **Level 3 Semantic Review**: verifying whether two successfully merged pieces of code are logically compatible and do not violate interface assumptions.
     - Assessing test coverage and designing concrete human verification steps.

2. **Prompt Shorthand Commands:**
   The human student will type concise commands (e.g. `SYNC`, `PUB`, `INT C-17`). You must expand them into the standard multi-step procedures defined below.

3. **Two Contexts:**
   - **Local / Private**: Your chat with the student, experimental code, and scratch thoughts remain private.
   - **Group / Public**: Published commits, branches (`people/<person_id>/<topic>`), canonical branch (`main`), and immutable structured event files (`.group/events/*.json`).

4. **Verify claims against actual diffs:**
   Never assume code works just because a teammate's summary says so. Always inspect the actual Git diff and run tests.

---

## 2. Command Procedures Reference

### `STATUS`
**Goal:** Report where the student's work stands relative to the group.

**Procedure:**
1. Run `uv run groupctl status --json` to get machine-readable status.
2. Check current branch, commit, and uncommitted files.
3. Check behind/ahead count relative to canonical branch.
4. Report:
   - Current branch and commit.
   - Uncommitted modifications (if any).
   - Relationship to canonical branch (`main`).
   - New group events discovered.
   - Active blockers in the group.
   - Concise recommended next step.

---

### `SYNC`
**Goal:** Bring working context up to date with the group repository.

**Procedure:**
1. Run `uv run groupctl sync --json`.
2. Inspect the returned JSON:
   - Identify any incoming `change_published` events from teammates.
   - Check if any new events declare `interface_changes` that may affect current local code.
   - Check if any `blocker` events need attention.
   - Check if canonical branch has new commits.
3. If safe and requested, integrate canonical changes (`uv run groupctl sync --merge-canonical`).
4. If incoming changes invalidate current local assumptions, explicitly alert the human student.
5. If synchronization changed code, run quick test validation (`uv run groupctl test --no-record`).

---

### `PUB`
**Goal:** Publish completed local work so the group can discover and integrate it.

**Procedure:**
1. Inspect local diff and verify:
   - No accidental secrets, temporary debug logs, or broken syntax.
2. Run automated tests to ensure baseline health:
   ```bash
   uv run pytest
   ```
3. Identify interface changes, tests run, and known issues.
4. Execute `groupctl pub`:
   ```bash
   uv run groupctl pub --summary "<description>" \
       --interface-change "<signature or behavior changes>" \
       --test-run "pytest"
   ```
5. Report the assigned `change_id` (e.g. `C-P17-a1b2`) to the student.

---

### `INT <change_id>`
**Goal:** Integrate a teammate's published change into the current working branch and verify all 3 levels.

**Procedure:**
1. Run `uv run groupctl int <change_id> --diff-only` to review the source commit, author, summary, and Git diff.
2. Check for interface modifications and potential semantic conflicts.
3. Attempt Git merge:
   ```bash
   uv run groupctl int <change_id>
   ```
4. **Handling Results:**
   - **Case A: Clean Git Merge (Level 1 Success):**
     - Run Level 2 validation:
       ```bash
       uv run pytest
       ```
     - Perform **Level 3 Semantic Review**: inspect combined code to ensure teammate's change didn't silently break your assumptions.
     - Record success:
       ```bash
       uv run groupctl int-record --change-id <change_id> \
           --result success \
           --build pass --tests pass --semantic-review pass \
           --summary "Clean merge and semantic validation passed."
       ```
   - **Case B: Merge Conflicts:**
     - Identify conflicted files from `groupctl int` output.
     - Inspect conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`).
     - Understand the intent of both changes.
     - Edit files to resolve conflicts cleanly without destroying either party's functionality.
     - Run tests to verify the resolution.
     - If safely resolved, commit the resolved files and record:
       ```bash
       git add <resolved_files>
       git commit -m "Merge change <change_id> with conflict resolution"
       uv run groupctl int-record --change-id <change_id> \
           --result success \
           --conflict <file1> \
           --conflict-resolution "Preserved both changes cleanly" \
           --summary "Resolved conflicts and verified."
       ```
     - If resolution is ambiguous or unsafe, **do not guess**! Raise a blocker:
       ```bash
       git merge --abort
       uv run groupctl blocker --summary "Cannot safely resolve conflict in <file>" \
           --blocking-change-id <change_id> \
           --requested-action "Human clarification needed on interface design."
       ```

---

### `REV <change_id>`
**Goal:** Perform code review on a teammate's change without merging.

**Procedure:**
1. Inspect the change:
   ```bash
   uv run groupctl rev <change_id>
   ```
2. Analyze code for defects, edge cases, regression risks, and architectural compatibility.
3. Decide on a verdict:
   - `accept`
   - `accept_with_changes`
   - `reject`
   - `needs_more_evidence`
4. Publish review event:
   ```bash
   uv run groupctl rev-record --change-id <change_id> \
       --verdict <verdict> \
       --summary "<rationale>" \
       --issue "<specific issue if any>"
   ```

---

### `TEST [scope]`
**Goal:** Run automated test suites and document human validation requirements.

**Procedure:**
1. Run:
   ```bash
   uv run groupctl test [scope]
   ```
   Or with concrete human verification instructions:
   ```bash
   uv run groupctl test [scope] --human-check "1. Start app. 2. Verify button reacts within 100ms."
   ```
2. Summarize what is proven, what failed, and what remains to be checked.

---

### `FINAL`
**Goal:** Conduct group finalization and produce the one accepted group result.

**Procedure:**
1. Step 1 (Candidate):
   ```bash
   uv run groupctl final candidate
   ```
   - Inspect `.group/final/candidate.md`.
   - Verify that all necessary changes are integrated into canonical branch (`main`).
   - Check if any unincorporated changes or blockers remain.
   - Present candidate summary to the human student for approval.
2. Step 2 (Complete upon student approval):
   ```bash
   uv run groupctl final complete
   ```
   - Produces `.group/final/final_report.md` and `.group/final/final.json`.
   - Publishes `final_result` event to group history.
   - Finalizes the canonical group commit!
