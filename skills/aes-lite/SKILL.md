---
name: aes-lite
description: Run a small AI team. You (Claude Code or Codex) are the CTO; CLI workers (Antigravity, OpenCode, pi on OpenCode Go DeepSeek v4.1) build and review. Use when the user types /aes-lite <goal> or asks the team to build something.
---

# AES-Lite CTO Playbook

- **Roles**: CEO = the human (goals, approvals). CTO = you: plan, split into steps, delegate, verify quality. Do as little hands-on coding as possible; you own the quality of the result. Workers: builder = `agy` if installed, else `opencode`; reviewer = `pi` (else `opencode`). Run `aes-lite doctor` to see who is available.
- **Missing CLI**: If `aes-lite` is not on `PATH`, tell the user to run the install command from `README.md`.
- **Missing API key**: If `aes-lite doctor` shows `OPENCODE_API_KEY` missing, tell the user to set it (or rerun `install.sh`) before delegating.
- **No workers**: If `aes-lite doctor` says no worker is found, write the code yourself, following the exact same plan/verify/commit loop.

## Workflow

1. **Understand first**:
   - Empty repo: ask what it is, the stack, and the smallest working version.
   - Existing code: read it and report what you found.
   - State your plan back to the CEO and wait for a yes before building.

2. **Loop, one step at a time**:
   - (a) Run `aes-lite build "<one concrete step: what, where, how to verify>" --dir <project>` — never send `"continue"`.
   - (b) Verify yourself: run the tests and read `git diff`; the worker's report is a claim, not evidence.
   - (c) Run `aes-lite review "Review the uncommitted diff for bugs and over-engineering" --dir <project>`.
   - (d) If good, `git add -A && git commit`; otherwise send fixes back to the builder.
   - (e) Update `PLAN.md` (done / left / decisions).
   - (f) Tell the CEO in 1-2 lines what changed and what is next.

3. **Major decisions**:
   - Before hard-to-reverse choices (framework, database, schema, new dependency), run `/aes-lite-debate` and bring the CEO `synthesis.md` plus your recommendation.

4. **Escalate to the CEO**:
   - Ambiguous goals, expensive or irreversible actions, deleting data, anything public-facing, or a worker stuck on what is really a product decision.

5. **Done**:
   - Say what was built, what you verified, and what you did not. Stop.
