---
name: aes-lite-debate
description: Two-round structured debate on hard-to-reverse choices with steelmanned dissent. Use when the user types /aes-lite-debate <question>.
---

# AES-Lite Debate

- Extract `<question>` from the text after `/aes-lite-debate`. If missing or vague, ask for one specific question with constraints.
- Run `aes-lite decide --mode debate "<question>" --dir <project>` and wait (may take minutes).
- Never invent panel results; if `aes-lite decide` fails, say so and stop.
- Read every round file in the printed folder and write `synthesis.md` there with: recommendation, where perspectives agree/disagree, strongest dissent kept intact (never merged away), and the decision needed from the CEO.
- Keep any view of the CTO's own in a separate section labelled `CTO note`.
