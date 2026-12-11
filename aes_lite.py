#!/usr/bin/env python3
"""Minimal headless AI-team launcher (aes-lite)."""

from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

WORKERS = ("agy", "opencode", "pi")
DECIDE_PANEL_ORDER = ("opencode", "pi", "agy")
DEFAULT_MODEL = "deepseek-v4.1-flash"
NO_WORKER_MSG = "No worker found: the CTO does the work itself."
DECIDE_MODES = {
    "idea": (1, "give 3 ranked options, one line each with the main trade-off"),
    "brainstorm": (2, "give many distinct directions with trade-offs"),
    "debate": (
        2,
        "state your stance, the strongest argument AGAINST your own stance, and a recommendation",
    ),
}


def get_model() -> str:
    return os.environ.get("AES_LITE_MODEL") or DEFAULT_MODEL


def find_workers() -> dict[str, str | None]:
    return {name: shutil.which(name) for name in WORKERS}


def resolve_roles(found: dict[str, str | None] | None = None) -> tuple[str | None, str | None]:
    if found is None:
        found = find_workers()
    builder = "agy" if found.get("agy") else ("opencode" if found.get("opencode") else None)
    reviewer = "pi" if found.get("pi") else ("opencode" if found.get("opencode") else None)
    return builder, reviewer


def build_worker_prompt(task: str) -> str:
    worker_md = Path(__file__).resolve().parent / "worker.md"
    instructions = worker_md.read_text(encoding="utf-8")
    return f"{instructions}\n\n---\nTASK FROM THE CTO:\n{task}"


def build_command(
    agent: str,
    prompt: str,
    target_dir: str,
    *,
    read_only: bool = False,
) -> list[str]:
    model = get_model()
    if agent == "agy":
        return ["agy", "--dangerously-skip-permissions", f"--add-dir={target_dir}", f"-p={prompt}"]
    if agent == "opencode":
        return ["opencode", "run", "--model", f"opencode-go/{model}", "--dir", target_dir, prompt]
    if agent == "pi":
        cmd = ["pi", "-p", "--no-session", "--provider", "opencode-go", "--model", model]
        if read_only:
            cmd.extend(["--tools", "read,grep,find,ls"])
        cmd.extend(["--", prompt])
        return cmd
    raise ValueError(f"Unknown worker: {agent}")


def _decode_stream(data: str | bytes | None) -> str:
    if data is None:
        return ""
    if isinstance(data, bytes):
        return data.decode("utf-8", errors="replace")
    return data


def _save_run_log(target_dir: str, agent: str, text: str) -> Path:
    runs_dir = Path(target_dir) / ".aes-lite" / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    log_path = runs_dir / f"{ts}-{agent}.md"
    log_path.write_text(text, encoding="utf-8")
    return log_path


def run_worker(
    agent: str,
    prompt: str,
    target_dir: str,
    timeout: int,
    *,
    read_only: bool = False,
) -> tuple[int, str]:
    cmd = build_command(agent, prompt, target_dir, read_only=read_only)
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=os.environ,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        partial = _decode_stream(exc.stdout) + _decode_stream(exc.stderr)
        msg = f"Error: {agent} timed out after {timeout}s."
        log_text = f"{partial}\n{msg}\n" if partial else f"{msg}\n"
        _save_run_log(target_dir, agent, log_text)
        if partial:
            print(partial, end="" if partial.endswith("\n") else "\n")
        print(msg)
        return 124, partial

    combined = _decode_stream(proc.stdout) + _decode_stream(proc.stderr)
    _save_run_log(target_dir, agent, combined)
    if combined:
        print(combined, end="" if combined.endswith("\n") else "\n")
    return proc.returncode, combined


def cmd_doctor() -> int:
    found = find_workers()
    builder, reviewer = resolve_roles(found)
    key_status = "set" if os.environ.get("OPENCODE_API_KEY") else "missing"

    for name in WORKERS:
        path = found[name]
        if path:
            print(f"{name}: found ({path})")
        else:
            print(f"{name}: missing")

    print(f"OPENCODE_API_KEY (opencode + pi): {key_status}")
    if key_status == "missing":
        print("Set it: export OPENCODE_API_KEY=<key from your admin>")
    print(f"model: {get_model()}")
    print(f"builder: {builder or 'none'}")
    print(f"reviewer: {reviewer or 'none'}")
    if builder is None:
        print(NO_WORKER_MSG)
    return 0


def cmd_build(task: str, target_dir: str, timeout: int) -> int:
    builder, _ = resolve_roles()
    if builder is None:
        print(NO_WORKER_MSG)
        return 3
    prompt = build_worker_prompt(task)
    rc, _ = run_worker(builder, prompt, target_dir, timeout)
    return rc


def cmd_review(task: str, target_dir: str, timeout: int) -> int:
    _, reviewer = resolve_roles()
    if reviewer is None:
        print(NO_WORKER_MSG)
        return 3
    prompt = build_worker_prompt(task)
    if reviewer == "opencode":
        prompt = f"{prompt}\n\nDo not edit files."
    rc, _ = run_worker(reviewer, prompt, target_dir, timeout, read_only=(reviewer == "pi"))
    return rc


def cmd_do(worker: str, task: str, target_dir: str, timeout: int) -> int:
    if shutil.which(worker) is None:
        print(f"Error: worker '{worker}' not found on PATH.")
        return 2
    prompt = build_worker_prompt(task)
    rc, _ = run_worker(worker, prompt, target_dir, timeout)
    return rc


def cmd_decide(mode: str, question: str, target_dir: str, timeout: int) -> int:
    panel = [w for w in DECIDE_PANEL_ORDER if shutil.which(w)]
    if len(panel) < 2:
        print(f"Need at least 2 available workers for decide; found {len(panel)}.")
        return 3

    rounds, instruction = DECIDE_MODES[mode]
    shuffled = list(panel)
    random.shuffle(shuffled)
    letters = [chr(ord("A") + i) for i in range(len(shuffled))]
    letter_to_agent = dict(zip(letters, shuffled))

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    decision_dir = Path(target_dir) / ".aes-lite" / "decisions" / f"{ts}-{mode}"
    round1_dir = decision_dir / "round-1"
    round1_dir.mkdir(parents=True, exist_ok=True)
    (decision_dir / "meta.json").write_text(
        json.dumps(letter_to_agent, indent=2) + "\n",
        encoding="utf-8",
    )

    round1_prompt = (
        f"Question:\n{question}\n\n"
        f"Instructions:\n{instruction}.\n"
        "Do not edit files. Answer directly in markdown."
    )

    round1_outputs: dict[str, str] = {}
    for letter, agent in letter_to_agent.items():
        rc, out = run_worker(agent, round1_prompt, target_dir, timeout, read_only=(agent == "pi"))
        if rc == 124:
            return 124
        round1_outputs[letter] = out
        (round1_dir / f"Perspective-{letter}.md").write_text(out, encoding="utf-8")

    if rounds == 2:
        round2_dir = decision_dir / "round-2"
        round2_dir.mkdir(parents=True, exist_ok=True)
        for letter, agent in letter_to_agent.items():
            other_letters = [other for other in letter_to_agent if other != letter]
            random.shuffle(other_letters)
            others_block = "\n\n".join(
                f"## Perspective {other}\n{round1_outputs[other]}" for other in other_letters
            )
            round2_prompt = (
                f"Question:\n{question}\n\n"
                f"Instructions:\n{instruction}.\n"
                "Below are the other participants' Round 1 perspectives (in random order). "
                "Review them, challenge your own assumptions, and provide your revised response.\n"
                "Do not edit files. Answer directly in markdown.\n\n"
                f"{others_block}"
            )
            rc, out = run_worker(agent, round2_prompt, target_dir, timeout, read_only=(agent == "pi"))
            if rc == 124:
                return 124
            (round2_dir / f"Perspective-{letter}.md").write_text(out, encoding="utf-8")

    print(decision_dir)
    print("CTO: read the rounds, write synthesis.md with your recommendation, then ask the CEO to decide.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aes_lite")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    sub.add_parser("doctor")

    for name in ("build", "review"):
        p = sub.add_parser(name)
        p.add_argument("task")
        p.add_argument("--dir", default=".")
        p.add_argument("--timeout", type=int, default=1800)

    p_do = sub.add_parser("do")
    p_do.add_argument("worker", choices=WORKERS)
    p_do.add_argument("task")
    p_do.add_argument("--dir", default=".")
    p_do.add_argument("--timeout", type=int, default=1800)

    p_decide = sub.add_parser("decide")
    p_decide.add_argument("--mode", choices=tuple(DECIDE_MODES), required=True)
    p_decide.add_argument("question")
    p_decide.add_argument("--dir", default=".")
    p_decide.add_argument("--timeout", type=int, default=1800)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.subcommand == "doctor":
        return cmd_doctor()
    if args.subcommand == "build":
        return cmd_build(args.task, args.dir, args.timeout)
    if args.subcommand == "review":
        return cmd_review(args.task, args.dir, args.timeout)
    if args.subcommand == "do":
        return cmd_do(args.worker, args.task, args.dir, args.timeout)
    if args.subcommand == "decide":
        return cmd_decide(args.mode, args.question, args.dir, args.timeout)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
