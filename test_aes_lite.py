import contextlib
import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aes_lite


class TestAesLite(unittest.TestCase):
    def test_command_lists_and_model_override(self):
        prompt = "hello prompt"
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                aes_lite.build_command("agy", prompt, "/work"),
                ["agy", "--dangerously-skip-permissions", "--add-dir=/work", f"-p={prompt}"],
            )
            self.assertEqual(
                aes_lite.build_command("opencode", prompt, "/work"),
                ["opencode", "run", "--model", "opencode-go/deepseek-v4.1-flash", "--dir", "/work", prompt],
            )
            self.assertEqual(
                aes_lite.build_command("pi", prompt, "/work"),
                [
                    "pi",
                    "-p",
                    "--no-session",
                    "--provider",
                    "opencode-go",
                    "--model",
                    "deepseek-v4.1-flash",
                    "--",
                    prompt,
                ],
            )
            self.assertEqual(
                aes_lite.build_command("pi", prompt, "/work", read_only=True),
                [
                    "pi",
                    "-p",
                    "--no-session",
                    "--provider",
                    "opencode-go",
                    "--model",
                    "deepseek-v4.1-flash",
                    "--tools",
                    "read,grep,find,ls",
                    "--",
                    prompt,
                ],
            )

        with patch.dict(os.environ, {"AES_LITE_MODEL": "deepseek-reasoner"}, clear=True):
            self.assertEqual(
                aes_lite.build_command("opencode", prompt, "/work"),
                ["opencode", "run", "--model", "opencode-go/deepseek-reasoner", "--dir", "/work", prompt],
            )
            self.assertEqual(
                aes_lite.build_command("pi", prompt, "/work", read_only=True),
                [
                    "pi",
                    "-p",
                    "--no-session",
                    "--provider",
                    "opencode-go",
                    "--model",
                    "deepseek-reasoner",
                    "--tools",
                    "read,grep,find,ls",
                    "--",
                    prompt,
                ],
            )

    def test_builder_and_reviewer_fallback_and_none_exit_3(self):
        # All available: builder=agy, reviewer=pi
        with patch("shutil.which", side_effect=lambda name: f"/bin/{name}"):
            self.assertEqual(aes_lite.resolve_roles(), ("agy", "pi"))

        # Fallback: only opencode available -> builder=opencode, reviewer=opencode
        with patch("shutil.which", side_effect=lambda name: "/bin/opencode" if name == "opencode" else None):
            self.assertEqual(aes_lite.resolve_roles(), ("opencode", "opencode"))

        # Only pi available -> builder=None, reviewer=pi
        with patch("shutil.which", side_effect=lambda name: "/bin/pi" if name == "pi" else None):
            self.assertEqual(aes_lite.resolve_roles(), (None, "pi"))

        # None available -> build and review exit 3 with CTO message
        with patch("shutil.which", return_value=None):
            self.assertEqual(aes_lite.resolve_roles(), (None, None))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_build = aes_lite.main(["build", "implement x"])
            self.assertEqual(rc_build, 3)
            self.assertIn("No worker found: the CTO does the work itself.", buf.getvalue())

            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc_review = aes_lite.main(["review", "check x"])
            self.assertEqual(rc_review, 3)
            self.assertIn("No worker found: the CTO does the work itself.", buf.getvalue())

    def test_build_review_do_and_env_passthrough(self):
        worker_text = (Path(aes_lite.__file__).resolve().parent / "worker.md").read_text(encoding="utf-8")
        expected_prompt = f"{worker_text}\n\n---\nTASK FROM THE CTO:\nadd feature"

        with tempfile.TemporaryDirectory() as tmpdir:
            def fake_which(name: str) -> str | None:
                return f"/usr/bin/{name}" if name in ("agy", "opencode", "pi") else None

            fake_proc = subprocess.CompletedProcess(args=[], returncode=0, stdout="done\n", stderr="")

            with patch("shutil.which", side_effect=fake_which), patch(
                "subprocess.run", return_value=fake_proc
            ) as mock_run:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = aes_lite.main(["build", "add feature", "--dir", tmpdir, "--timeout", "120"])
                self.assertEqual(rc, 0)
                self.assertEqual(buf.getvalue(), "done\n")
                args, kwargs = mock_run.call_args
                self.assertEqual(
                    args[0],
                    ["agy", "--dangerously-skip-permissions", f"--add-dir={tmpdir}", f"-p={expected_prompt}"],
                )
                self.assertIs(kwargs["env"], os.environ)
                self.assertEqual(kwargs["timeout"], 120)

                runs = list((Path(tmpdir) / ".aes-lite" / "runs").glob("*-agy.md"))
                self.assertEqual(len(runs), 1)
                self.assertEqual(runs[0].read_text(encoding="utf-8"), "done\n")

            # Review falls back to opencode when pi is missing and adds "Do not edit files."
            with patch(
                "shutil.which", side_effect=lambda n: "/usr/bin/opencode" if n == "opencode" else None
            ), patch("subprocess.run", return_value=fake_proc) as mock_run:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = aes_lite.main(["review", "check diff", "--dir", tmpdir])
                self.assertEqual(rc, 0)
                cmd = mock_run.call_args[0][0]
                self.assertEqual(cmd[:5], ["opencode", "run", "--model", f"opencode-go/{aes_lite.get_model()}", "--dir"])
                self.assertIn("Do not edit files.", cmd[6])

            # Review uses pi with --tools read,grep,find,ls when pi is present
            with patch("shutil.which", side_effect=fake_which), patch(
                "subprocess.run", return_value=fake_proc
            ) as mock_run:
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = aes_lite.main(["review", "check diff", "--dir", tmpdir])
                self.assertEqual(rc, 0)
                cmd = mock_run.call_args[0][0]
                self.assertIn("--tools", cmd)
                tools_idx = cmd.index("--tools")
                self.assertEqual(cmd[tools_idx + 1], "read,grep,find,ls")
                self.assertEqual(cmd[tools_idx + 2], "--")

            # `do` exits 2 if requested worker is missing
            with patch("shutil.which", return_value=None):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = aes_lite.main(["do", "pi", "task", "--dir", tmpdir])
                self.assertEqual(rc, 2)

    def test_timeout_exits_124(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("shutil.which", side_effect=lambda n: f"/bin/{n}"), patch(
                "subprocess.run", side_effect=subprocess.TimeoutExpired(cmd=["agy"], timeout=5, output=b"part")
            ):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = aes_lite.main(["build", "slow task", "--dir", tmpdir, "--timeout", "5"])
                self.assertEqual(rc, 124)
                self.assertIn("timed out", buf.getvalue().lower())

    def test_decide_anonymity_rounds_and_meta(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            # < 2 workers -> exit 3
            with patch("shutil.which", side_effect=lambda n: "/bin/pi" if n == "pi" else None):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = aes_lite.main(["decide", "--mode", "debate", "Use SQLite?", "--dir", tmpdir])
                self.assertEqual(rc, 3)

            recorded_calls: list[tuple[str, str, list[str]]] = []

            def fake_run(cmd, **kwargs):
                agent = cmd[0]
                prompt = cmd[-1][3:] if agent == "agy" else cmd[-1]
                recorded_calls.append((agent, prompt, cmd))
                round_num = "2" if "Round 1 perspectives" in prompt else "1"
                return subprocess.CompletedProcess(
                    args=cmd,
                    returncode=0,
                    stdout=f"Round {round_num} analysis: option alpha and trade-off.\n",
                    stderr="",
                )

            with patch("shutil.which", side_effect=lambda n: f"/bin/{n}"), patch(
                "subprocess.run", side_effect=fake_run
            ):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = aes_lite.main(["decide", "--mode", "debate", "Should we ship step 1?", "--dir", tmpdir])
                self.assertEqual(rc, 0)
                out_lines = buf.getvalue().strip().splitlines()
                self.assertEqual(
                    out_lines[-1],
                    "CTO: read the rounds, write synthesis.md with your recommendation, then ask the CEO to decide.",
                )

            decisions = list((Path(tmpdir) / ".aes-lite" / "decisions").glob("*-debate"))
            self.assertEqual(len(decisions), 1)
            decision_dir = decisions[0]

            meta = json.loads((decision_dir / "meta.json").read_text(encoding="utf-8"))
            self.assertEqual(set(meta.keys()), {"A", "B", "C"})
            self.assertEqual(set(meta.values()), {"opencode", "pi", "agy"})

            # 3 agents * 2 rounds = 6 invocations; pi must run read-only in both rounds
            self.assertEqual(len(recorded_calls), 6)
            pi_calls = [cmd for agent, _, cmd in recorded_calls if agent == "pi"]
            self.assertEqual(len(pi_calls), 2)
            for pi_cmd in pi_calls:
                self.assertIn("--tools", pi_cmd)
                tools_idx = pi_cmd.index("--tools")
                self.assertEqual(pi_cmd[tools_idx + 1], "read,grep,find,ls")
                self.assertEqual(pi_cmd[tools_idx + 2], "--")

            round2_calls = [(agent, prompt) for agent, prompt, _ in recorded_calls[3:]]
            agent_name_re = re.compile(r"\b(agy|opencode|pi)\b", re.IGNORECASE)

            for agent, prompt in round2_calls:
                self.assertIsNone(agent_name_re.search(prompt), f"Agent name leaked in round-2 prompt for {agent}")
                own_letter = next(letter for letter, name in meta.items() if name == agent)
                for letter in meta:
                    if letter == own_letter:
                        self.assertNotIn(f"Perspective {letter}", prompt)
                    else:
                        self.assertIn(f"Perspective {letter}", prompt)

            for round_name in ("round-1", "round-2"):
                round_dir = decision_dir / round_name
                files = sorted(round_dir.glob("Perspective-*.md"))
                self.assertEqual([f.name for f in files], ["Perspective-A.md", "Perspective-B.md", "Perspective-C.md"])
                for f in files:
                    content = f.read_text(encoding="utf-8")
                    self.assertIsNone(agent_name_re.search(content), f"Agent name leaked in {f}")

    def test_doctor_never_prints_opencode_api_key(self):
        sentinel = "sk-SENTINEL-DO-NOT-PRINT-12345"
        with patch.dict(os.environ, {"OPENCODE_API_KEY": sentinel, "AES_LITE_MODEL": "deepseek-custom"}, clear=True), patch(
            "shutil.which", side_effect=lambda n: "/usr/local/bin/pi" if n == "pi" else None
        ):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = aes_lite.main(["doctor"])
            self.assertEqual(rc, 0)
            output = buf.getvalue()
            self.assertNotIn(sentinel, output)
            self.assertIn("OPENCODE_API_KEY (opencode + pi): set", output)
            self.assertNotIn("Set it: export OPENCODE_API_KEY=", output)
            self.assertNotIn("DEEPSEEK_API_KEY", output)
            self.assertIn("pi: found (/usr/local/bin/pi)", output)
            self.assertIn("agy: missing", output)
            self.assertIn("opencode: missing", output)
            self.assertIn("model: deepseek-custom", output)
            self.assertIn("No worker found: the CTO does the work itself.", output)

        with patch.dict(os.environ, {}, clear=True), patch("shutil.which", return_value=None):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = aes_lite.main(["doctor"])
            self.assertEqual(rc, 0)
            output = buf.getvalue()
            self.assertIn("OPENCODE_API_KEY (opencode + pi): missing", output)
            self.assertIn("Set it: export OPENCODE_API_KEY=<key from your admin>", output)


if __name__ == "__main__":
    unittest.main()
