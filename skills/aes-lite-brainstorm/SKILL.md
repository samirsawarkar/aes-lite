---
name: aes-lite-brainstorm
description: Divergent directions with trade-offs across two anonymous rounds. Use when the user types /aes-lite-brainstorm <question>.
---

# AES-Lite Brainstorm

- Extract `<question>` from the text after `/aes-lite-brainstorm`. If missing or vague, ask for one specific question with constraints.
- Run `aes-lite decide --mode brainstorm "<question>" --dir <project>` and wait (may take minutes).
- Never invent panel results; if `aes-lite decide` fails, say so and stop.
- Read every round file in the printed folder and write `synthesis.md` there with **grouped directions and trade-offs**.
- Keep any view of the CTO's own in a separate section labelled `CTO note`.
