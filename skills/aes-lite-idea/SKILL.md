---
name: aes-lite-idea
description: Quick ranked options with trade-offs from the worker panel. Use when the user types /aes-lite-idea <question>.
---

# AES-Lite Idea

- Extract `<question>` from the text after `/aes-lite-idea`. If missing or vague, ask for one specific question with constraints.
- Run `aes-lite decide --mode idea "<question>" --dir <project>` and wait (may take minutes).
- Never invent panel results; if `aes-lite decide` fails, say so and stop.
- Read every round file in the printed folder and write `synthesis.md` there with a **ranked shortlist** and trade-offs.
- Keep any view of your own in a separate section labelled `CTO note`.
