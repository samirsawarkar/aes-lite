# aes-lite

Minimal CTO + CLI-worker AI-team launcher and skill pack. You (Claude Code or Codex) act as the CTO—planning, delegating concrete steps, and verifying diffs/tests—while headless CLI workers build, review, and debate options.

## Roles

| Role | Agent | Purpose |
| --- | --- | --- |
| CEO | Human | Goals, product decisions, approvals |
| CTO | Claude Code / Codex | Planning, delegation, verification, synthesis |
| Builder | `agy` (fallback: `opencode`) | Implement one concrete step |
| Reviewer | `pi` (fallback: `opencode`) | Read-only diff review & anonymous panel |

## Requirements

- Python 3.10+ (stdlib only)
- `git`
- Claude Code or Codex
- OpenCode Go subscription

## Install & Update

```bash
git clone https://github.com/samirsawarkar/aes-lite ~/.aes-lite && ~/.aes-lite/install.sh
```

Update:

```bash
git -C ~/.aes-lite pull
```

## Worker Setup

- **opencode**: install `opencode` and run `opencode auth login` (select OpenCode Go).
- **pi**: install `pi` and set `OPENCODE_API_KEY` in your shell profile (`export OPENCODE_API_KEY=...`).
- **agy** (optional): install Antigravity CLI if using it as primary builder.

> Never commit your API key. Keep `OPENCODE_API_KEY` in your shell environment only.

## Usage

Skills inside Claude Code or Codex:
- `/aes-lite <goal>` — CTO build/verify/review loop
- `/aes-lite-idea <question>` — 1-round ranked options with trade-offs
- `/aes-lite-brainstorm <question>` — 2-round divergent directions
- `/aes-lite-debate <question>` — 2-round structured debate with steelmanned dissent

Terminal commands:
- `aes-lite doctor`
- `aes-lite build "<task>" [--dir PATH] [--timeout SEC]`
- `aes-lite review "<task>" [--dir PATH] [--timeout SEC]`
- `aes-lite do <agy|opencode|pi> "<task>" [--dir PATH] [--timeout SEC]`
- `aes-lite decide --mode idea|brainstorm|debate "<question>" [--dir PATH] [--timeout SEC]`

## Environment Variables

- `AES_LITE_MODEL` — model for `opencode` and `pi` (default: `deepseek-v4.1-flash`)
- `AES_LITE_BIN_DIR` — symlink destination for `aes-lite` during `install.sh` (default: `~/.local/bin`)

## Tests

```bash
python3 -m unittest test_aes_lite
```
