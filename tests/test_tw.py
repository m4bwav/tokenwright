# harvestwright: kitaekatt-cache-report https://github.com/kitaekatt/plugins-kit/tree/main/plugins/cache-kit tier - 2026-11-28
# harvestwright: alla-headroom https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/advanced_llm_apps/llm_optimization_tools/headroom_context_optimization adopt-partly - 2026-12-03
# harvestwright: alla-toon https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/advanced_llm_apps/llm_optimization_tools/toonify_token_optimization adopt-partly - 2026-12-03
import errno
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "tokenwright" / "scripts"))
import tw  # noqa: E402


def run(*argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        tw.main(list(argv))
    return buf.getvalue()


def line(rec):
    return json.dumps(rec) + "\n"


def use(i, name, inp):
    return line({"type": "assistant", "requestId": "r%d" % i,
                 "message": {"id": "m%d" % i, "usage": {"input_tokens": 10, "output_tokens": 5,
                                                        "cache_read_input_tokens": 100},
                             "content": [{"type": "tool_use", "id": "t%d" % i, "name": name, "input": inp}]}})


def result(i, text, error=False):
    return line({"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "t%d" % i, "content": text, "is_error": error}]}})


class Changed(unittest.TestCase):
    def test_new_unchanged_changed(self):
        with tempfile.TemporaryDirectory() as d:
            f, snaps = Path(d, "a.txt"), str(Path(d, "snaps"))
            f.write_text("one\ntwo\nthree\n")
            self.assertIn("new", run("changed", str(f), "--snapshots", snaps))
            self.assertIn("all unchanged", run("changed", str(f), "--snapshots", snaps))
            time.sleep(0.01)
            f.write_text("one\nTWO\nthree\n")
            out = run("changed", str(f), "--snapshots", snaps)
            self.assertIn("changed", out)
            self.assertIn("+TWO", out)
            self.assertIn("-two", out)

    def test_line_count(self):
        with tempfile.TemporaryDirectory() as d:
            f, snaps = Path(d, "a.txt"), str(Path(d, "snaps"))
            f.write_bytes(b"one\ntwo\nthree\n")
            self.assertIn("(3 lines", run("changed", str(f), "--snapshots", snaps))
            self.assertEqual([tw._line_count(b) for b in (b"", b"a", b"a\nb")], [0, 1, 2])

    def test_touched_same_content(self):
        with tempfile.TemporaryDirectory() as d:
            f, snaps = Path(d, "a.txt"), str(Path(d, "snaps"))
            f.write_text("x\n")
            run("changed", str(f), "--snapshots", snaps)
            st = f.stat()
            os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))
            self.assertIn("same content", run("changed", str(f), "--snapshots", snaps))

    def test_dry_run_keeps_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            f, snaps = Path(d, "a.txt"), str(Path(d, "snaps"))
            f.write_text("x\n")
            run("changed", str(f), "--snapshots", snaps, "--dry-run")
            self.assertIn("new", run("changed", str(f), "--snapshots", snaps))


class Score(unittest.TestCase):
    def transcript(self, d):
        big = "\n".join("line %d" % i for i in range(500))
        p = Path(d, "s.jsonl")
        p.write_text("".join([
            use(1, "Read", {"file_path": "/x/big.py"}), result(1, big),
            use(2, "Read", {"file_path": "/x/big.py"}), result(2, big),
            use(3, "Bash", {"command": "cat /x/log.txt"}), result(3, "a\nb\n"),
            use(4, "Bash", {"command": "make"}), result(4, "boom", True),
            use(5, "Bash", {"command": "make"}), result(5, "boom", True),
            use(6, "Grep", {"pattern": "x"}), result(6, "y" * 30000),
            # the same response written twice must count its usage once
            use(6, "Grep", {"pattern": "x"}),
        ]))
        return p

    def test_kinds(self):
        with tempfile.TemporaryDirectory() as d:
            sinks, usage, n = tw.score(self.transcript(d))
            kinds = {s[0] for s in sinks}
            self.assertEqual(kinds, {"whole-read", "repeat read", "shell-cat", "retry", "big-output"})
            self.assertEqual(usage["turns"], 6)
            big = [s for s in sinks if s[0] == "big-output"][0]
            self.assertEqual(big[1], tw.tokens(30000))

    def test_whole_read_hint_names_outline_for_code(self):
        self.assertIn("tw.py outline", tw.whole_read_hint("src/app.py"))
        self.assertIn("readwright", tw.whole_read_hint("docs/guide.md"))

    def test_carried_cost_counts_later_turns(self):
        with tempfile.TemporaryDirectory() as d:
            sinks, _, _ = tw.score(self.transcript(d))
            first = [s for s in sinks if s[0] == "whole-read"][0]
            self.assertEqual(first[5], first[1] * 5)   # read on turn 1 of 6

    def test_second_whole_read_counted_once(self):
        with tempfile.TemporaryDirectory() as d:
            sinks, _, _ = tw.score(self.transcript(d))
            reads = [s for s in sinks if s[0] in ("whole-read", "repeat read")]
            self.assertEqual([(s[0], s[2]) for s in reads], [("whole-read", 1), ("repeat read", 2)])

    def test_edit_between_reads(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "s.jsonl")
            p.write_text("".join([use(1, "Read", {"file_path": "/a"}), result(1, "x"),
                                  use(2, "Edit", {"file_path": "/a"}), result(2, "ok"),
                                  use(3, "Read", {"file_path": "/a"}), result(3, "x")]))
            sinks, _, _ = tw.score(p)
            self.assertEqual([s[0] for s in sinks], ["re-read after own edit"])

    def test_poll_from_third_run(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "s.jsonl")
            p.write_text("".join(use(i, "Bash", {"command": "git status"}) + result(i, "clean")
                                 for i in range(1, 5)))
            sinks, _, _ = tw.score(p)
            self.assertEqual([(s[0], s[2]) for s in sinks], [("poll", 3), ("poll", 4)])

    def test_debug_loop_on_third_failure_in_a_row(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "s.jsonl")
            calls = [use(i, "Bash", {"command": "build %d" % i}) + result(i, "boom", error=True) for i in range(1, 5)]
            calls.append(use(5, "Bash", {"command": "build ok"}) + result(5, "ok"))
            calls += [use(i, "Bash", {"command": "x %d" % i}) + result(i, "boom", error=True) for i in (6, 7)]
            p.write_text("".join(calls))
            sinks, _, _ = tw.score(p)
            self.assertEqual([(s[0], s[2]) for s in sinks], [("debug-loop", 3)])

    def test_repeated_result_record_counted_once(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "s.jsonl")
            p.write_text(use(1, "Grep", {"pattern": "x"}) + result(1, "y" * 30000) * 2)
            sinks, _, _ = tw.score(p)
            self.assertEqual([s[0] for s in sinks], ["big-output"])

    def test_subagent_transcripts_are_scored(self):
        with tempfile.TemporaryDirectory() as d:
            main = self.transcript(d)
            sub = Path(d, "s", "subagents")
            sub.mkdir(parents=True)
            Path(sub, "agent-a1.jsonl").write_text(use(1, "Grep", {"pattern": "z"}) + result(1, "y" * 40000))
            data = json.loads(run("score", str(main), "--json"))
            self.assertEqual(data["subagents"]["count"], 1)
            self.assertEqual(data["subagents"]["usage"]["output_tokens"], 5)
            self.assertEqual(data["subagents"]["waste_tokens"], tw.tokens(40000))
            self.assertTrue(any(s["what"].startswith("[subagent a1]") for s in data["sinks"]))
            text = run("score", str(main))
            self.assertIn("subagents 1:", text)
            self.assertEqual(json.loads(run("score", str(main), "--json", "--no-subagents")).get("subagents"), None)

    def test_json_output(self):
        with tempfile.TemporaryDirectory() as d:
            data = json.loads(run("score", str(self.transcript(d)), "--json"))
            self.assertIn("carried_cache_read_tokens", data)

    def test_round_trips(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "rt.jsonl")
            p.write_text("".join([use(1, "Read", {"file_path": "a"}), result(1, "x"),
                                  use(2, "Grep", {"pattern": "b"}), result(2, "y"),
                                  use(3, "Bash", {"command": "ls"}), result(3, "z")]))
            rt = json.loads(run("score", str(p), "--json"))["round_trips"]
            self.assertEqual((rt["tool_turns"], rt["serial_read_pairs"], rt["next_turn_context_tokens"]), (3, 1, 110))
            self.assertIn("round trips: 3 tool turns, 100% single-call; 1 lone", run("score", str(p)))

    def test_chainable_turns(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "ch.jsonl")
            talk = line({"type": "assistant", "requestId": "r5", "message": {"id": "m5", "usage": {
                "input_tokens": 1, "output_tokens": 1}, "content": [{"type": "text", "text": "Now the tests."},
                {"type": "tool_use", "id": "t5", "name": "Bash", "input": {"command": "test"}}]}})
            p.write_text("".join([use(1, "Bash", {"command": "build"}), result(1, "ok"),
                                  use(2, "Bash", {"command": "test"}), result(2, "boom", error=True),
                                  use(3, "Bash", {"command": "build"}), result(3, "ok"),
                                  use(4, "Bash", {"command": "lint"}), result(4, "ok"),
                                  talk, result(5, "ok")]))
            rt = json.loads(run("score", str(p), "--json"))["round_trips"]
            self.assertEqual((rt["shell_turns"], rt["chainable_turns"]), (5, 2))
            self.assertIn("chainable: 2 of 5 shell turns (40%)", run("score", str(p)))

    def _chain(self, recs):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "c.jsonl")
            p.write_text("".join(recs))
            rt = json.loads(run("score", str(p), "--json"))["round_trips"]
            return rt["chainable_turns"], rt["back_to_back_turns"]

    def test_chainable_guard_counts(self):
        self.assertEqual(self._chain([
            use(1, "Bash", {"command": "git commit -qm 'fix parser'"}), result(1, "[main 3f2a9c1] fix parser\n 1 file changed"),
            use(2, "Bash", {"command": "git show --stat"}), result(2, "ok")]), (1, 1))

    def test_chainable_output_dependency_does_not_count(self):
        self.assertEqual(self._chain([
            use(1, "Bash", {"command": "grep -n TryPlay src/Turn.cs"}), result(1, "412:    bool TryPlay(Card c)"),
            use(2, "Bash", {"command": "sed -n 400,440p src/Turn.cs; sed -n 412p src/Turn.cs"}), result(2, "ok")]), (0, 1))

    def test_chainable_user_text_breaks(self):
        self.assertEqual(self._chain([
            use(1, "Bash", {"command": "make"}), result(1, "ok"),
            line({"type": "user", "message": {"content": "now run the tests"}}),
            use(2, "Bash", {"command": "make test"}), result(2, "ok")]), (0, 0))

    def test_cache_read_rates_named(self):
        with tempfile.TemporaryDirectory() as d:
            text = run("score", str(self.transcript(d)))
            self.assertIn("0.025x Fable", text)
            self.assertNotIn("a tenth of input", text)


class Repeats(unittest.TestCase):
    def test_sequence_across_sessions(self):
        with tempfile.TemporaryDirectory() as d:
            files = []
            for k in range(3):
                p = Path(d, "%d.jsonl" % k)
                p.write_text("".join([use(1, "Bash", {"command": "cd /r%d && git pull" % k}), result(1, ""),
                                      use(2, "Bash", {"command": "python build.py %d" % k}), result(2, ""),
                                      use(3, "Bash", {"command": "gh release create v%d" % k}), result(3, "")]))
                files.append(str(p))
            out = run("repeats", *files, "--min-sessions", "3")
            self.assertIn("3 sessions, 3 steps", out)
            self.assertIn("git pull", out)


class Skill(unittest.TestCase):
    def test_findings(self):
        with tempfile.TemporaryDirectory() as d:
            s = Path(d, "demo")
            (s / "references").mkdir(parents=True)
            body = "\n".join("%d. step" % i for i in range(20))
            s.joinpath("SKILL.md").write_text("---\nname: demo\ndescription: %s\n---\n%s\nSee references/index.md\n"
                                              % ("d" * 1100, body))
            s.joinpath("references", "index.md").write_text("read linked.md")
            s.joinpath("references", "linked.md").write_text("z" * 3000)
            s.joinpath("references", "orphan.md").write_text("z" * 3000)
            rep = tw.skill_report(s)
            text = " ".join(m for _, m in rep["findings"])
            self.assertIn("1100 chars", text)
            self.assertIn("script candidate", text)
            self.assertIn("orphan.md", text)
            self.assertNotIn("linked.md (", text)

    def test_repeated_findings_fold_into_one_line(self):
        with tempfile.TemporaryDirectory() as d:
            body = "\n".join("%d. step" % i for i in range(20))
            for i in range(5):
                s = Path(d, "s%d" % i)
                s.mkdir()
                s.joinpath("SKILL.md").write_text("---\nname: s%d\ndescription: x\n---\n%s\n" % (i, body))
            Path(d, "s4", "orphan.md").write_text("z" * 3000)
            out = run("skill", d)
            self.assertEqual(out.count("script candidate"), 1)
            self.assertIn("5 skills", out)
            self.assertIn("orphan.md", out)


class Catalog(unittest.TestCase):
    def test_forwards_to_tidy(self):
        self.assertTrue(tw.TIDY.is_file())
        self.assertEqual(tw.main(["catalog", "version"]), 0)


class Hook(unittest.TestCase):
    def test_off_by_default(self):
        os.environ.pop("TOKENWRIGHT_HOOKS", None)
        sys.stdin = io.StringIO(json.dumps({"tool_name": "Read", "tool_input": {"file_path": __file__}}))
        self.assertEqual(run("hook", "pre"), "")

    def test_block_large_read(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "big.txt")
            f.write_text("x" * 100000)
            os.environ["TOKENWRIGHT_HOOKS"] = "block"
            try:
                sys.stdin = io.StringIO(json.dumps({"tool_name": "Read", "tool_input": {"file_path": str(f)}}))
                out = json.loads(run("hook", "pre"))
                self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
                sys.stdin = io.StringIO(json.dumps({"tool_name": "Read",
                                                    "tool_input": {"file_path": str(f), "limit": 20}}))
                self.assertEqual(run("hook", "pre"), "")
            finally:
                os.environ.pop("TOKENWRIGHT_HOOKS", None)

    def test_meter_counts_an_image_at_its_token_cost(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ["TOKENWRIGHT_HOOKS"] = "warn"
            os.environ["TOKENWRIGHT_METER_DIR"] = d
            try:
                ev = {"session_id": "s2", "tool_name": "Read", "tool_input": {"file_path": "shot.png"},
                      "tool_response": {"type": "image", "file": {"base64": "A" * 680000}}}
                sys.stdin = io.StringIO(json.dumps(ev))
                self.assertEqual(run("hook", "post"), "")   # base64 is not what the model pays for
                self.assertEqual(run("meter", "s2").strip(), "tw ~1k")
            finally:
                os.environ.pop("TOKENWRIGHT_HOOKS", None)
                os.environ.pop("TOKENWRIGHT_METER_DIR", None)

    def test_mcp_screenshot_is_not_a_big_output(self):
        # R-20261219-2: 5 of 23 post nudges in 60 sessions were browser screenshots sized by their base64
        with tempfile.TemporaryDirectory() as d:
            os.environ["TOKENWRIGHT_HOOKS"] = "warn"
            os.environ["TOKENWRIGHT_METER_DIR"] = d
            try:
                for resp in ([{"type": "text", "text": "ok"}, {"type": "image", "data": "A" * 400000}],
                             {"content": [{"type": "image", "source": {"data": "A" * 400000}}]}):
                    ev = {"session_id": "s7", "tool_name": "mcp__claude-in-chrome__computer",
                          "tool_input": {"action": "screenshot"}, "tool_response": resp}
                    sys.stdin = io.StringIO(json.dumps(ev))
                    self.assertEqual(run("hook", "post"), "")
                self.assertEqual(run("meter", "s7").strip(), "tw ~3k")
            finally:
                os.environ.pop("TOKENWRIGHT_HOOKS", None)
                os.environ.pop("TOKENWRIGHT_METER_DIR", None)

    def test_bash_counts_only_stdout_and_stderr(self):
        # T-20261116-12: bashEditDiff (files a command edited) is in tool_response but not in context
        with tempfile.TemporaryDirectory() as d:
            os.environ["TOKENWRIGHT_HOOKS"] = "warn"
            os.environ["TOKENWRIGHT_METER_DIR"] = d
            try:
                ev = {"session_id": "s4", "tool_name": "Bash", "tool_input": {"command": "sed -i x f"},
                      "tool_response": {"stdout": "ok", "stderr": "", "interrupted": False,
                                        "bashEditDiff": "d" * 120000}}
                sys.stdin = io.StringIO(json.dumps(ev))
                self.assertEqual(run("hook", "post"), "")
                self.assertEqual(run("meter", "s4").strip(), "tw ~0k")
            finally:
                os.environ.pop("TOKENWRIGHT_HOOKS", None)
                os.environ.pop("TOKENWRIGHT_METER_DIR", None)

    def test_big_output_gets_no_nudge(self):
        # 2026-12-19 verdict: the post nudge changed nothing measurable (R-20261219-2), so it is gone
        with tempfile.TemporaryDirectory() as d:
            os.environ["TOKENWRIGHT_HOOKS"] = "warn"
            os.environ["TOKENWRIGHT_METER_DIR"] = d
            try:
                ev = {"session_id": "s9", "tool_name": "Bash", "tool_input": {"command": "cat log"},
                      "tool_response": {"stdout": "x" * 40000, "stderr": ""}}
                sys.stdin = io.StringIO(json.dumps(ev))
                self.assertEqual(run("hook", "post"), "")
            finally:
                os.environ.pop("TOKENWRIGHT_HOOKS", None)
                os.environ.pop("TOKENWRIGHT_METER_DIR", None)

    def test_meter_skips_subagent_tool_output(self):
        # T-20261116-7: a subagent's tool output never enters the main context
        with tempfile.TemporaryDirectory() as d:
            os.environ["TOKENWRIGHT_HOOKS"] = "warn"
            os.environ["TOKENWRIGHT_METER_DIR"] = d
            try:
                ev = {"session_id": "s3", "agent_id": "a1", "tool_name": "Grep", "tool_response": "x" * 120000}
                sys.stdin = io.StringIO(json.dumps(ev))
                out = run("hook", "post")
                self.assertNotIn("meter", out)
                self.assertEqual(run("meter", "s3").strip(), "tw ~0k")
            finally:
                os.environ.pop("TOKENWRIGHT_HOOKS", None)
                os.environ.pop("TOKENWRIGHT_METER_DIR", None)

    def test_meter_speaks_once_per_step(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ["TOKENWRIGHT_HOOKS"] = "warn"
            os.environ["TOKENWRIGHT_METER_DIR"] = d
            try:
                ev = {"session_id": "s1", "tool_name": "Read", "tool_response": "x" * 60000}
                sys.stdin = io.StringIO(json.dumps(ev))
                self.assertEqual(run("hook", "post"), "")   # ~26k tokens, below the first step
                sys.stdin = io.StringIO(json.dumps(ev))
                out = json.loads(run("hook", "post"))       # ~52k, crosses 43k
                self.assertIn("meter: ~52k", out["hookSpecificOutput"]["additionalContext"])
                self.assertEqual(run("meter", "s1").strip(), "tw ~52k")
            finally:
                os.environ.pop("TOKENWRIGHT_HOOKS", None)
                os.environ.pop("TOKENWRIGHT_METER_DIR", None)


class Note(unittest.TestCase):
    def test_saved_must_be_a_count(self):
        import contextlib
        self.assertEqual(run("note", "--saved", "12k", "--why", "w").strip(), "noted")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            tw.main(["note", "--saved", "lots"])


class HookProcess(unittest.TestCase):
    def test_off_exits_before_heavy_imports(self):
        import subprocess
        env = dict(os.environ)
        env.pop("TOKENWRIGHT_HOOKS", None)
        env["PYTHONVERBOSE"] = "1"
        r = subprocess.run([sys.executable, str(Path(tw.__file__)), "hook", "post"], input="{}", text=True,
                           capture_output=True, env=env)
        self.assertEqual(r.returncode, 0)
        self.assertNotIn("import 'argparse'", r.stderr)
        self.assertNotIn("import 'json'", r.stderr)


class Compare(unittest.TestCase):
    def test_best_past_session(self):
        with tempfile.TemporaryDirectory() as d:
            clean = "".join(use(i, "Grep", {"pattern": "p%d" % i}) + result(i, "ok") for i in range(12))
            Path(d, "old.jsonl").write_text(clean)
            now = Path(d, "now.jsonl")
            now.write_text(clean + use(99, "Bash", {"command": "cat big.txt"}) + result(99, "y" * 8000))
            os.utime(Path(d, "old.jsonl"), (1, 1))
            out = run("score", str(now), "--compare", "5")
            self.assertIn("best of 1 past sessions here ~0 (old.jsonl)", out)



class Versions(unittest.TestCase):
    def test_tidy_follows_plugin_version(self):
        import re
        root = Path(tw.__file__).resolve().parents[3]
        tidy = (root / "skills" / "tokenwright-catalog" / "scripts" / "tidy.py").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'^VERSION = "([^"]+)"', tidy, re.M).group(1), tw.VERSION)
        for rel in (".claude-plugin/plugin.json", "plugin.json"):
            self.assertEqual(json.loads((root / rel).read_text(encoding="utf-8"))["version"], tw.VERSION, rel)
        skills = sorted((root / "skills").glob("*/SKILL.md"))
        self.assertEqual(len(skills), 3)
        for p in skills:  # AGENTS.md: a release bumps these too; they sat at 0.3.8 through 0.4.36
            m = re.search(r'^  version: "?([0-9.]+)"?$', p.read_text(encoding="utf-8"), re.M)
            self.assertEqual(m.group(1), tw.VERSION, p.parent.name)


class CopilotCli(unittest.TestCase):
    def test_copilot_events_are_scored(self):
        big = "x" * 40000
        recs = [{"type": "user.message", "data": {"content": "hi"}},
                {"type": "session.usage_record", "data": {"usage": {"inputTokens": 100, "outputTokens": 10,
                 "cacheReadTokens": 50, "cacheWriteTokens": 5, "reasoningTokens": 2}}},
                {"type": "tool.execution_start", "data": {"toolCallId": "c1", "toolName": "bash",
                 "arguments": {"command": "make test"}}},
                {"type": "tool.execution_complete", "data": {"toolCallId": "c1", "success": True,
                 "result": {"content": big}}}]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "events.jsonl"
            p.write_text("\n".join(json.dumps(r) for r in recs), encoding="utf-8")
            sinks, usage, n = tw.score(p)
            self.assertEqual(n, 1)
            # Copilot inputTokens includes cache reads and writes (T-20261116-11); input is the uncached rest
            self.assertEqual(usage["input_tokens"], 45)
            self.assertEqual(usage["output_tokens"], 12)
            self.assertEqual(usage["cache_read_input_tokens"], 50)
            self.assertTrue(any(s[0] == "big-output" and "Bash" in s[3] for s in sinks))


class TokenRate(unittest.TestCase):
    def test_measured_rate(self):
        # T-20261116-10: current models bill about 2.3 characters a token for tool output, not 4
        self.assertEqual(tw.tokens(2300), 1000)
        self.assertEqual(tw.tokens(1), 1)

    def test_meter_step_keeps_its_character_count(self):
        # the meter was tuned at 25k tokens of chars/4, about 100k characters
        self.assertAlmostEqual(tw.METER_STEP_TOKENS * tw.CHARS_PER_TOKEN, 100000, delta=2000)


class SkillPaths(unittest.TestCase):
    """T-20261116-13: SKILL.md bodies name tw.py by an absolute path in Claude Code."""

    def test_skill_bodies_use_skill_dir(self):
        root = os.path.join(os.path.dirname(__file__), "..", "skills")
        for name in ("tokenwright", "tokenwright-skills"):
            body = open(os.path.join(root, name, "SKILL.md"), encoding="utf-8").read()
            self.assertIn("${CLAUDE_SKILL_DIR}", body, name)
            self.assertNotIn("python ../tokenwright/scripts/tw.py", body, name)
            self.assertNotIn("`python scripts/tw.py", body, name)

    def test_script_advice_cites_speedrunner(self):
        root = os.path.join(os.path.dirname(__file__), "..", "skills")
        for rel in (("tokenwright-skills", "SKILL.md"), ("tokenwright", "references", "scripting.md")):
            self.assertIn("arxiv.org/abs/2608.11338", open(os.path.join(root, *rel), encoding="utf-8").read(), rel)


class Window(unittest.TestCase):
    def test_replay_and_long_share(self):
        sizes = [100, 300, 500, 700]
        self.assertEqual(tw.window_replay(sizes, 1000), 1600)
        self.assertEqual(tw.compaction_replay(sizes, 1000), (1600, 0, 0))
        # passes 400 at 500 and 700: each compaction re-sends the context (500, then 500), and the next
        # request carries the first request (100) plus the summary (0 here) plus its own growth (200)
        self.assertEqual(tw.compaction_replay(sizes, 400, summary=0), (100 + 300 + 500 + 300 + 500 + 300, 2, 1))
        self.assertAlmostEqual(tw.long_share(sizes, 400), 75.0)

    # harvestwright: paper 2612.05657 https://arxiv.org/abs/2612.05657 tier - 2026-12-21
    def test_replay_summary_floor_and_edges(self):
        sizes = [20, 60, 100, 140, 180]
        total, k, q = tw.compaction_replay(sizes, 120, summary=30)
        # passes 120 at 140: compaction sends 140, then 20 + 30 + 40 = 90; 180 becomes 130 > 120: again
        self.assertEqual((k, q), (2, 1))
        self.assertEqual(total, 20 + 60 + 100 + 140 + 90 + 130 + 90)
        self.assertEqual(tw.compaction_replay([], 100), (0, 0, 0))
        self.assertEqual(tw.compaction_replay([0, 0], 100), (0, 0, 0))
        # a drop in the transcript itself (its own /compact) is kept, never negative
        total, k, _q = tw.compaction_replay([20, 60, 150, 30, 40], 100, summary=10)
        self.assertEqual(k, 1)
        self.assertEqual(total, 20 + 60 + 150 + (20 + 10 + 90) + 30 + 40)
        # one request that grows past the window on its own is sent whole
        self.assertEqual(tw.compaction_replay([20, 150], 100, summary=10), (20 + 150 + 150, 1, 0))
        # a window below the floor re-compacts on every request
        _t, k, q = tw.compaction_replay([50, 60, 70, 80], 55, summary=10)
        self.assertEqual((k, q), (3, 2))

    def test_score_window_json(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.jsonl"
            recs = []
            for i, cr in enumerate(range(20000, 320001, 20000)):
                recs.append(line({"type": "assistant", "requestId": "w%d" % i, "message": {"id": "w%d" % i,
                                  "usage": {"input_tokens": 0, "output_tokens": 1, "cache_read_input_tokens": cr},
                                  "content": []}}))
            p.write_text("".join(recs), encoding="utf-8")
            data = json.loads(run("score", str(p), "--json", "--window", "200000"))
            self.assertEqual(data["context_tokens"], sum(range(20000, 320001, 20000)))
            self.assertEqual(data["summary_tokens"], tw.COMPACT_SUMMARY)
            want = tw.compaction_replay(list(range(20000, 320001, 20000)), 200000)
            self.assertEqual((data["context_tokens_at_window"], data["compactions_at_window"],
                              data["quick_recompactions_at_window"]), want)
            self.assertEqual(data["compactions_at_window"], 1)
            text = run("score", str(p), "--window", "200000")
            self.assertIn("if compacted at 200K", text)
            self.assertIn("1 compactions", text)
            self.assertIn("not cost", text)
            data = json.loads(run("score", str(p), "--json", "--window", "100000", "--summary", "0"))
            self.assertEqual(data["summary_tokens"], 0)
            self.assertGreaterEqual(data["compactions_at_window"], 2)

    def test_score_window_rejects_bad_values(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.jsonl"
            p.write_text(line({"type": "assistant", "requestId": "w", "message": {"id": "w", "usage": {
                "input_tokens": 5, "output_tokens": 1}, "content": []}}), encoding="utf-8")
            for args in (("--window", "-5"), ("--window", "100", "--summary", "-1"), ("--summary", "10")):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = tw.main(["score", str(p)] + list(args))
                self.assertEqual(rc, 2, args)
                self.assertIn("--window must be", buf.getvalue(), args)


# harvestwright: kitaekatt-cache-report https://github.com/kitaekatt/plugins-kit/tree/main/plugins/cache-kit tier - 2026-11-28
# harvestwright: alla-headroom https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/advanced_llm_apps/llm_optimization_tools/headroom_context_optimization adopt-partly - 2026-12-03
class CacheBust(unittest.TestCase):
    def test_two_hour_gap_large_write_is_one_bust(self):
        rows = [("2026-11-01T10:00:00Z", 0, 20000, 0), ("2026-11-01T10:01:00Z", 0, 500, 20000),
                ("2026-11-01T12:01:00Z", 0, 21000, 0), ("2026-11-01T12:02:00Z", 0, 300, 21000)]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.jsonl"
            p.write_text("".join(line({"type": "assistant", "requestId": "c%d" % i, "timestamp": ts,
                                       "message": {"id": "c%d" % i, "content": [], "usage": {
                                           "input_tokens": inp, "output_tokens": 1, "cache_creation_input_tokens": w,
                                           "cache_read_input_tokens": r,
                                           "cache_creation": {"ephemeral_1h_input_tokens": w}}}})
                                 for i, (ts, inp, w, r) in enumerate(rows)), encoding="utf-8")
            self.assertEqual(tw.cache_busts(p), [(3, 21000, 7200, "pause", 3600)])
            text = run("score", str(p))
            self.assertIn("cache hit 49.5%, writes 1h 41800 / 5m 0", text)
            self.assertIn("re-wrote 21000 cache tokens after 2h00m idle", text)
            data = json.loads(run("score", str(p), "--json"))
            self.assertEqual([s["kind"] for s in data["sinks"]], ["cache-bust"])

    def test_each_lost_cache_names_its_cause(self):
        def request(i, ts, write, read, tool=None):
            return {"type": "assistant", "requestId": "k%d" % i, "timestamp": "2026-11-01T10:%sZ" % ts, "message": {
                "id": "k%d" % i, "content": [{"type": "tool_use", "id": "t%d" % i, "name": tool, "input": {}}] if tool
                else [], "usage": {"input_tokens": 0, "output_tokens": 1, "cache_creation_input_tokens": write,
                                   "cache_read_input_tokens": read}}}
        rows = [request(1, "00:00", 4000, 0), request(2, "00:05", 60000, 4000),      # new text, nothing lost
                {"type": "system", "subtype": "compact_boundary", "timestamp": "2026-11-01T10:03:00Z"},
                request(3, "03:05", 50000, 4000, "ToolSearch"),                      # after the compaction
                request(4, "03:08", 51000, 4000),                                    # after the tool load
                request(8, "12:00", 0, 0),                                           # a limit notice, no request
                request(5, "13:08", 55500, 0),                                       # after ten idle minutes
                request(6, "13:10", 300, 55500), request(7, "13:12", 52000, 4000)]   # two seconds, no tool load
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.jsonl"
            p.write_text("".join(line(r) for r in rows), encoding="utf-8")
            self.assertEqual(tw.cache_busts(p), [(3, 50000, 180, "compaction", 300), (4, 51000, 3, "tools", 300),
                                                 (6, 55500, 600, "pause", 300), (8, 52000, 2, "change", 300)])
            text = json.dumps(json.loads(run("score", str(p), "--json"))["sinks"])
            self.assertEqual([text.count(w) for w in ("after a compaction", "right after ToolSearch", "after 10m00s idle",
                                                      "only 0m02s after the last one")], [1, 1, 1, 1])
            self.assertEqual(text.count("a pause over the cache TTL"), 1)

    def test_a_cache_lives_from_request_to_request_as_long_as_it_was_written_for(self):
        def score(life, times):
            rows = []
            for i, (sent, done, write, read) in enumerate(times):
                rows += [{"type": "user", "timestamp": "2026-11-01T1%sZ" % sent, "message": {"content": "go"}},
                         {"type": "assistant", "requestId": "t%d" % i, "timestamp": "2026-11-01T1%sZ" % done,
                          "message": {"id": "t%d" % i, "content": [], "usage": {
                              "input_tokens": 0, "output_tokens": 1, "cache_creation_input_tokens": write,
                              "cache_read_input_tokens": read,
                              "cache_creation": {"ephemeral_%s_input_tokens" % life: write}}}}]
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "s.jsonl"
                p.write_text("".join(line(r) for r in rows), encoding="utf-8")
                return tw.cache_busts(p), json.dumps(json.loads(run("score", str(p), "--json"))["sinks"])
        # three minutes of thinking, then a tool: 137 s after the answer, 320 s after the request
        busts, text = score("5m", [("0:44:00", "0:47:04", 90000, 0), ("0:49:20", "0:49:22", 71000, 20000)])
        self.assertEqual(busts, [(2, 71000, 320, "pause", 300)])
        self.assertIn("5m from request to request", text)
        # 40 minutes do not end a cache written for an hour: something else changed
        busts, text = score("1h", [("0:00:00", "0:00:09", 90000, 0), ("0:40:00", "0:40:05", 71000, 20000)])
        self.assertEqual(busts, [(2, 71000, 2400, "change", 3600)])
        self.assertIn("only 40m00s after the last one", text)


# harvestwright: kevintngo-paper-city-skill https://github.com/kevintngo/paper-city-skill tier - 2026-11-28
def _png(w, h):
    return bytes.fromhex("89504e470d0a1a0a0000000d") + b"IHDR" + w.to_bytes(4, "big") + h.to_bytes(4, "big") + bytes(9)


def _jpeg(w, h, sof=0xC0):
    app0 = bytes.fromhex("ffe00010") + b"JFIF" + bytes(10)      # a segment to skip before the frame header
    quant = bytes.fromhex("ffdb0043") + bytes(65)
    frame = bytes([0xFF, sof]) + bytes.fromhex("001108") + h.to_bytes(2, "big") + w.to_bytes(2, "big") + bytes(10)
    return bytes.fromhex("ffd8") + app0 + quant + frame + bytes.fromhex("ffd9")


def _gif(w, h):
    return b"GIF89a" + w.to_bytes(2, "little") + h.to_bytes(2, "little") + bytes(3)


def _bmp(w, h):
    return b"BM" + bytes(16) + w.to_bytes(4, "little") + (-h).to_bytes(4, "little", signed=True) + bytes(28)


def _webp(kind, w, h):
    if kind == "VP8 ":
        body = bytes(3) + bytes.fromhex("9d012a") + w.to_bytes(2, "little") + h.to_bytes(2, "little")
    elif kind == "VP8L":
        body = bytes([0x2F]) + ((w - 1) | ((h - 1) << 14)).to_bytes(4, "little")
    else:
        body = bytes(4) + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")
    body += bytes(8)
    chunk = kind.encode() + len(body).to_bytes(4, "little") + body
    return b"RIFF" + (4 + len(chunk)).to_bytes(4, "little") + b"WEBP" + chunk


class QuietReadNudge(unittest.TestCase):
    """arXiv:2612.02442: no nudge on a deliberate read, at most one per file per session."""
    def _pre(self, inp, session="s1", agent=None):
        ev = {"tool_name": "Read", "tool_input": inp, "session_id": session}
        if agent:
            ev["agent_id"] = agent
        sys.stdin = io.StringIO(json.dumps(ev))
        return run("hook", "pre")

    def test_once_per_file_and_silent_on_choices(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ["TOKENWRIGHT_HOOKS"] = "warn"
            os.environ["TOKENWRIGHT_METER_DIR"] = d
            try:
                f, g = Path(d, "big.txt"), Path(d, "big2.txt")
                f.write_text("x" * 100000)
                g.write_text("x" * 100000)
                self.assertIn("tokenwright", self._pre({"file_path": str(f)}))
                self.assertEqual(self._pre({"file_path": str(f)}), "")
                self.assertEqual(self._pre({"file_path": str(g), "allow_large": True}), "")
                self.assertEqual(self._pre({"file_path": str(g), "offset": 10, "limit": 20}), "")
                self.assertIn("tokenwright", self._pre({"file_path": str(g)}))
                self.assertIn("tokenwright", self._pre({"file_path": str(f)}, session="s2"))
                self.assertIn("tokenwright", self._pre({"file_path": str(f)}, agent="a1"))
                os.environ["TOKENWRIGHT_HOOKS"] = "block"
                out = json.loads(self._pre({"file_path": str(f)}))
                self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
            finally:
                os.environ.pop("TOKENWRIGHT_HOOKS", None)
                os.environ.pop("TOKENWRIGHT_METER_DIR", None)


class Images(unittest.TestCase):
    def _pre(self, path, mode="warn"):
        os.environ["TOKENWRIGHT_HOOKS"] = mode
        try:
            sys.stdin = io.StringIO(json.dumps({"tool_name": "Read", "tool_input": {"file_path": str(path)}}))
            return run("hook", "pre")
        finally:
            os.environ.pop("TOKENWRIGHT_HOOKS", None)

    def test_size_from_each_header(self):
        made = {"a.png": _png(900, 675), "a.jpg": _jpeg(900, 675), "p.jpeg": _jpeg(900, 675, 0xC2),
                "a.gif": _gif(900, 675), "a.bmp": _bmp(900, 675), "lossy.webp": _webp("VP8 ", 900, 675),
                "lossless.webp": _webp("VP8L", 900, 675), "ext.webp": _webp("VP8X", 900, 675)}
        with tempfile.TemporaryDirectory() as d:
            for name, data in made.items():
                f = Path(d, name)
                f.write_bytes(data + bytes(60000))      # padded so the old byte count would have warned
                self.assertEqual(tw.image_size(f), (900, 675), name)
                self.assertEqual(tw.image_tokens(f), 33 * 25, name)
                self.assertEqual(self._pre(f), "", name)
                self.assertEqual(self._pre(f, "block"), "", name)

    def test_visual_tokens_match_the_documented_table(self):
        # https://platform.claude.com/docs/en/build-with-claude/vision, high-resolution and standard tier
        for (w, h), high, standard in (((200, 200), 64, 64), ((1000, 1000), 1296, 1296), ((1092, 1092), 1521, 1521),
                                       ((1920, 1080), 2691, 1560), ((2000, 1500), 3888, 1564),
                                       ((3840, 2160), 4784, 1560)):
            self.assertEqual(tw.visual_tokens(w, h), high, (w, h))
            self.assertAlmostEqual(tw.visual_tokens(w, h, 1568, 1568), standard, delta=8, msg=(w, h))
        self.assertEqual(tw.visual_tokens(5152, 56), 92)        # a long strip is shrunk by its edge: 2576 x 28

    def test_large_image_gets_resize_advice_and_is_never_denied(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "huge.png")
            f.write_bytes(_png(4000, 3000))
            for mode in ("warn", "block"):
                o = json.loads(self._pre(f, mode))["hookSpecificOutput"]
                self.assertIn("~4784 tokens", o["additionalContext"])      # the cap, not 4000 x 3000 / 750
                self.assertNotIn("Grep", o["additionalContext"])
                self.assertNotIn("permissionDecision", o)

    def test_corrupt_header_falls_back_to_the_byte_count(self):
        with tempfile.TemporaryDirectory() as d:
            for name, data in (("cut.jpg", _jpeg(900, 675)[:30]), ("text.png", b"not a picture"),
                               ("zero.gif", _gif(0, 675)), ("odd.webp", _webp("VP8 ", 900, 675)[:20])):
                f = Path(d, name)
                f.write_bytes(data + b"x" * 100000)
                self.assertIsNone(tw.image_tokens(f), name)
                self.assertIn("Grep", self._pre(f), name)
            self.assertIsNone(tw.image_tokens(Path(d, "missing.png")))

    def test_long_text_file_still_warns(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "long.txt")
            f.write_bytes(b"a line of text\n" * 12000)
            self.assertIn("Grep", self._pre(f))

    def test_skill_counts_images_on_demand(self):
        with tempfile.TemporaryDirectory() as d:
            s = Path(d, "demo")
            (s / "images").mkdir(parents=True)
            (s / "evals").mkdir()
            s.joinpath("SKILL.md").write_text("---\nname: demo\ndescription: x\n---\nLook at images/good.jpg\n")
            before = tw.skill_report(s)["on_demand_tokens"]
            s.joinpath("images", "good.jpg").write_bytes(_jpeg(900, 675) + bytes(60000))
            s.joinpath("images", "small.PNG").write_bytes(_png(300, 250))
            s.joinpath("images", "broken.gif").write_bytes(b"nothing")
            s.joinpath("evals", "fixture.png").write_bytes(_png(3000, 3000))
            rep = tw.skill_report(s)
            self.assertEqual(rep["images"], 3)
            self.assertEqual(rep["image_tokens"], 33 * 25 + 11 * 9 + tw.IMAGE_TOKENS)
            self.assertEqual(rep["on_demand_tokens"], before + rep["image_tokens"])
            self.assertIn("demo: on-demand includes 3 image(s), ~2524 tokens", run("skill", str(s)))


class CrushTest(unittest.TestCase):
    def crush(self, text, *extra):
        d = tempfile.mkdtemp()
        f = Path(d) / "in.txt"
        f.write_bytes(text.encode("utf-8"))
        o = run("crush", str(f), "--save", d, *extra)
        saved = Path(o.strip().splitlines()[-1].split("full output at ")[1])
        return o, saved.read_bytes().decode("utf-8")

    def test_piped_output_is_utf8(self):
        import subprocess
        d = tempfile.mkdtemp()
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        r = subprocess.run([sys.executable, str(Path(tw.__file__)), "crush", "-", "--save", d],
                           input="dash \u2014 here\n".encode("utf-8"), capture_output=True, env=env)
        self.assertEqual(r.returncode, 0)
        self.assertIn("dash \u2014 here".encode("utf-8"), r.stdout)

    def test_needle_kept_and_big_cut(self):
        rows = [{"ts": i, "level": "INFO", "msg": "request %d ok" % i, "svc": "api"} for i in range(100)]
        rows[67] = {"ts": 67, "level": "FATAL", "msg": "db down", "svc": "api"}
        text = json.dumps(rows, indent=2)
        o, saved = self.crush(text)
        self.assertIn('"FATAL"', o)
        self.assertIn("kept 6 of 100", o)
        self.assertLess(len(o), len(text) * 0.1)
        self.assertEqual(saved, text)

    def test_uniform_array_keeps_head_and_tail(self):
        o, _ = self.crush(json.dumps([{"n": i, "kind": "a"} for i in range(50)]), "--json")
        kept = json.loads(o.splitlines()[0])
        self.assertEqual([k["i"] for k in kept], [0, 1, 2, 48, 49])

    def test_flat_uniform_array_prints_csv(self):
        text = json.dumps([{"n": i, "kind": "a"} for i in range(50)])
        o, _ = self.crush(text)
        lines = o.splitlines()
        self.assertEqual(lines[0], "i,n,kind")
        self.assertEqual(lines[1:6], ["0,0,a", "1,1,a", "2,2,a", "48,48,a", "49,49,a"])
        j, _ = self.crush(text, "--json")
        self.assertLess(len(o), len(j))

    def test_csv_null_and_bool_like_json(self):
        rows = [{"n": i, "v": None, "b": True, "s": ""} for i in range(10)]
        rows[0]["b"] = False
        o, _ = self.crush(json.dumps(rows))
        self.assertEqual(o.splitlines()[1], "0,0,null,false,")
        self.assertEqual(o.splitlines()[2], "1,1,null,true,")

    def test_newline_value_stays_json(self):
        rows = [{"n": i, "s": "a"} for i in range(10)]
        rows[9]["s"] = "x\ny"
        o, _ = self.crush(json.dumps(rows))
        self.assertTrue(o.startswith("["))
        rows[9]["s"] = "x\ry"
        o, _ = self.crush(json.dumps(rows))
        self.assertTrue(o.startswith("["))
        rows[9]["s"] = "x y"
        o, _ = self.crush(json.dumps(rows))
        self.assertTrue(o.startswith("["))

    def test_literal_like_strings_stay_json(self):
        for s in ("null", "true", "1", "-2.5"):
            rows = [{"n": i, "s": "a"} for i in range(10)]
            rows[0]["s"] = s
            o, _ = self.crush(json.dumps(rows))
            self.assertTrue(o.startswith("["), s)

    def test_nonfinite_floats_and_odd_keys_stay_json(self):
        for text in ('[{"a":NaN},{"a":1.5}]', '[{"a":Infinity},{"a":1}]',
                     '[{"i":5},{"i":6}]', '[{"a\\nb":1},{"a\\nb":2}]', '[{"null":1},{"null":2}]'):
            o, _ = self.crush(text)
            self.assertTrue(o.startswith("["), text)

    def test_mixed_keys_stay_json(self):
        rows = [{"n": i, "kind": "a"} for i in range(50)]
        rows[1] = {"n": 1, "other": "b"}
        o, _ = self.crush(json.dumps(rows))
        self.assertTrue(o.startswith("["))
        json.loads(o.splitlines()[0])

    def test_object_with_array(self):
        o, _ = self.crush(json.dumps({"total": 30, "items": list(range(30))}))
        self.assertIn("{\"items\":[", o)
        self.assertIn("kept 5 of 30", o)

    def test_log_templates_and_off_level(self):
        lines = ["2026-12-03 10:00:%02d INFO served id=%d" % (i % 60, i) for i in range(200)]
        lines.insert(120, "2026-12-03 10:02:00 ERROR disk full")
        o, _ = self.crush("\n".join(lines) + "\n")
        self.assertIn("   200  #-#-# #:#:# INFO served id=#", o)
        self.assertIn("line 121: 2026-12-03 10:02:00 ERROR disk full", o)
        self.assertIn("201 lines, 2 templates, 1 off-level lines", o)


class Usage(unittest.TestCase):
    def rec(self, req, day, model, fresh, out, read, w5m=0, w1h=0):
        return line({"type": "assistant", "requestId": req, "timestamp": day + "T10:00:00Z",
                     "message": {"id": req, "model": model, "usage": {
                         "input_tokens": fresh, "output_tokens": out, "cache_read_input_tokens": read,
                         "cache_creation_input_tokens": w5m + w1h,
                         "cache_creation": {"ephemeral_5m_input_tokens": w5m, "ephemeral_1h_input_tokens": w1h}},
                         "content": []}})

    def test_rollup_dedupe_cost_cache_state(self):
        with tempfile.TemporaryDirectory() as d:
            proj = Path(d) / "proj-a"
            (proj / "s1" / "subagents").mkdir(parents=True)
            r1 = self.rec("q1", "2026-12-01", "claude-opus-5-5", 10, 1000, 0, w5m=1000000)
            (proj / "s1.jsonl").write_text(r1 + r1 + self.rec("q2", "2026-12-02", "claude-opus-5-5", 10, 0, 900000),
                                           encoding="utf-8")
            (proj / "s1" / "subagents" / "a.jsonl").write_text(
                self.rec("q3", "2026-12-02", "claude-sonnet-5", 0, 1000000, 0)
                + self.rec("q4", "2026-12-02", "mystery-model", 1, 1, 0), encoding="utf-8")
            calls = list(tw.usage_calls(d))
            self.assertEqual(len(calls), 4)                      # q1 counted once
            self.assertEqual({c["session"] for c in calls}, {"s1"})
            states = sorted(tw.cache_state(c) for c in calls)
            self.assertEqual(states, ["rebuilt", "reused", "uncached", "uncached"])
            rows = tw.usage_rollup(calls, "model")
            # opus 5.5: 1M 5m writes at 5 + 1000 out at 20/M + 900k reads at 0.2 + 20 fresh at 4/M
            self.assertAlmostEqual(rows["claude-opus-5-5"]["usd_micro"] / 1e6, 5 + 0.02 + 0.18 + 0.00008, 4)
            self.assertEqual(rows["claude-sonnet-5"]["usd_micro"], 10000000)
            self.assertEqual(rows["mystery-model"]["unpriced"], 1)
            self.assertEqual(len(list(tw.usage_calls(d, since="2026-12-02"))), 3)
            self.assertEqual(list(tw.usage_calls(d, project="nope")), [])
            out = run("usage", "--root", d, "--by", "day")
            self.assertIn("2026-12-02", out)
            self.assertIn("TOTAL", out)
            self.assertIn("left out of est_usd", out)

    def test_startup_share(self):
        with tempfile.TemporaryDirectory() as d:
            proj = Path(d) / "proj-a"
            (proj / "s1" / "subagents").mkdir(parents=True)
            day, opus = "2026-12-01", "claude-opus-5-5"          # 4 in, 20 out, cache read x0.05, 1h write x2
            first = self.rec("q1", day, opus, 0, 0, 40000, w1h=60000)
            (proj / "s1.jsonl").write_text(first + self.rec("q2", day, opus, 0, 10000, 100000, w1h=100000), encoding="utf-8")
            # a resumed copy opens with a call that is already counted: its start is still 100,000, not 300,000
            (proj / "s2.jsonl").write_text(first + self.rec("q3", day, opus, 0, 0, 300000), encoding="utf-8")
            (proj / "s1" / "subagents" / "a.jsonl").write_text(self.rec("q4", day, "claude-sonnet-5", 50000, 0, 0), encoding="utf-8")
            got = json.loads(run("usage", "--startup", "--by", "project", "--root", d, "--json"))
            row = got["rows"]["proj-a"]
            # q1 is all start: 40k reads 0.008 + 60k writes 0.48. q2: 100k reads 0.02 of 0.02 + 0.8 + 0.2. q3: 0.02 of 0.06
            self.assertAlmostEqual(row["startup_usd"], 0.488 + 0.02 + 0.02, 6)
            self.assertAlmostEqual(row["usd"], 0.488 + 1.02 + 0.06, 6)
            self.assertEqual((row["sessions"], row["startup_tokens"]), (2, 100000))
            # 10,000 tokens less: read from the cache in every one of the three calls
            self.assertAlmostEqual(row["step_usd"], 3 * 10000 * 4 * 0.05 / 1e6, 6)
            self.assertEqual(got["rows"]["subagents"]["startup_share"], 1.0)
            text = run("usage", "--startup", "--root", d)
            self.assertIn("Startup is", text)
            self.assertIn("no priced calls", run("usage", "--startup", "--root", d, "--project", "nope"))
            data = json.loads(run("usage", "--root", d, "--by", "project", "--json"))
            self.assertEqual(data["total"]["calls"], 4)
            self.assertTrue(data["tips"])

    def test_price_by_model_name(self):
        def cost(model, fast=False, **n):
            return tw.call_cost({"model": model, "fresh": 0, "out": 0, "read": 0, "w5m": 0, "w1h": 0, "fast": fast, **n})
        m = 1000000
        for model, fresh, out_, read, w1h in (      # dollars per million tokens, from the pricing page
                ("claude-fable-5-2", 8, 40, 0.2, 16), ("claude-fable-5-1", 10, 50, 0.25, 20),
                ("claude-fable-5", 10, 50, 1, 20), ("claude-opus-5-6", 4, 20, 0.2, 8),
                ("claude-opus-5", 5, 25, 0.5, 10), ("us.anthropic.claude-opus-4-5-20251101-v1:0", 5, 25, 0.5, 10),
                ("claude-opus-4-1-20250805", 15, 75, 1.5, 30), ("claude-opus-4-20250514", 15, 75, 1.5, 30),
                ("claude-sonnet-5-6[1m]", 2, 10, 0.1, 4), ("claude-sonnet-5", 2, 10, 0.2, 4),
                ("claude-sonnet-4-6", 3, 15, 0.3, 6), ("claude-haiku-4-5@20251001", 1, 5, 0.1, 2)):
            self.assertAlmostEqual(cost(model, fresh=m), fresh, 6, model)
            self.assertAlmostEqual(cost(model, out=m), out_, 6, model)
            self.assertAlmostEqual(cost(model, read=m), read, 6, model)
            self.assertAlmostEqual(cost(model, w1h=m), w1h, 6, model)
            self.assertAlmostEqual(cost(model, True, read=m, out=m), 2 * (read + out_), 6, model)
        # Haiku 5.5: a prompt over 100,000 tokens costs five times as much, its output too
        self.assertAlmostEqual(cost("claude-haiku-5-5", read=100000, out=m), 0.001 + 0.5, 6)
        self.assertAlmostEqual(cost("claude-haiku-5-5", read=100001, out=m), 0.005 + 2.5, 5)
        for unknown in ("claude-opus-9", "claude-opus-5-7", "claude-3-opus-20240229", "gpt-x", "", None):
            self.assertIsNone(cost(unknown, fresh=m), unknown)



class MediaTest(unittest.TestCase):
    def test_media_counts_images_and_big_output(self):
        import base64
        png = bytes.fromhex("89504e470d0a1a0a0000000d49484452") + (750).to_bytes(4, "big") + (100).to_bytes(4, "big") + b"\0" * 8
        img = {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                           "data": base64.b64encode(png).decode()}}
        recs = [
            {"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": "a", "name": "Read", "input": {"file_path": "x/contact_sheet.png"}},
                {"type": "tool_use", "id": "b", "name": "Bash", "input": {"command": "ffmpeg -i in.mp4 out.wav"}}]}},
            {"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": "a", "content": [img]},
                {"type": "tool_result", "tool_use_id": "b", "content": "x" * 30000}]}},
            {"type": "user", "message": {"content": [img]}},
        ]
        with tempfile.TemporaryDirectory() as d:
            Path(d, "p").mkdir()
            Path(d, "p", "s.jsonl").write_text("".join(line(r) for r in recs), encoding="utf-8")
            data = json.loads(run("media", "--root", d, "--json"))
        kinds = {k["kind"]: k for k in data["kinds"]}
        self.assertEqual(kinds["contact sheet (rank)"]["tokens"], 27 * 4)
        self.assertEqual(kinds["pasted image (caption/ocr)"]["count"], 1)
        self.assertEqual(kinds["audio/video command (stt/frames)"]["count"], 1)
        self.assertEqual(kinds["big text: shell output (triage)"]["tokens"], tw.tokens(30000))

    def test_media_splits_big_file_reads_by_later_edit(self):
        recs = [
            {"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": "r1", "name": "Read", "input": {"file_path": "C:/a/Big.cs"}},
                {"type": "tool_use", "id": "r2", "name": "Read", "input": {"file_path": "C:/a/log.txt"}},
                {"type": "tool_use", "id": "r3", "name": "Read", "input": {"file_path": "C:/p/tool-results/b1.txt"}}]}},
            {"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": "r1", "content": "x" * 30000},
                {"type": "tool_result", "tool_use_id": "r2", "content": "y" * 40000},
                {"type": "tool_result", "tool_use_id": "r3", "content": "z" * 50000}]}},
            {"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": "e1", "name": "Edit", "input": {"file_path": "c:/A/big.cs"}}]}},
        ]
        with tempfile.TemporaryDirectory() as d:
            Path(d, "p").mkdir()
            Path(d, "p", "s.jsonl").write_text("".join(line(r) for r in recs), encoding="utf-8")
            data = json.loads(run("media", "--root", d, "--json"))
        kinds = {k["kind"]: k for k in data["kinds"]}
        self.assertEqual(kinds["big text: file read, later edited (needed whole)"]["tokens"], tw.tokens(30000))
        self.assertEqual(kinds["big text: file read (search)"]["tokens"], tw.tokens(40000))
        self.assertEqual(kinds["big text: saved tool output re-read (triage)"]["tokens"], tw.tokens(50000))

    def test_image_read_split_by_what_the_image_is(self):
        self.assertEqual(tw.media_kind("Read", {"file_path": "D:/ComfyUI/output/video/x/seed12_v2.png"}),
                         "image read, render/frame (judge; keep)")
        self.assertEqual(tw.media_kind("Read", {"file_path": "C:/Users/u/OneDrive/Pictures/Screenshots/Screenshot 1.png"}),
                         "image read, screenshot/UI (ocr/caption)")
        self.assertEqual(tw.media_kind("Read", {"file_path": "C:/notes/diagram.png"}),
                         "image read, other (caption)")
        self.assertEqual(tw.media_kind("Read", {"file_path": "D:/books/Atlas.pdf"}), "image read, document page (ocr)")

    def test_media_splits_big_shell_output_by_intent(self):
        cmds = {"s1": "cd repo && cat AGENTS.md ai-docs/HANDOFF.md",
                "s2": "python rw.py read 'Some Book.epub' --chapter 3",
                "s3": "pytest -q"}
        recs = [
            {"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": k, "name": "Bash", "input": {"command": v}} for k, v in cmds.items()]}},
            {"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": k, "content": "x" * 30000} for k in cmds]}},
        ]
        with tempfile.TemporaryDirectory() as d:
            Path(d, "p").mkdir()
            Path(d, "p", "s.jsonl").write_text("".join(line(r) for r in recs), encoding="utf-8")
            data = json.loads(run("media", "--root", d, "--json"))
        kinds = {k["kind"]: k["count"] for k in data["kinds"]}
        self.assertEqual(kinds["big text: shell output, doc/state load (trim docs)"], 1)
        self.assertEqual(kinds["big text: shell output, book/paper reading (needed whole)"], 1)
        self.assertEqual(kinds["big text: shell output (triage)"], 1)


class StartDocsTest(unittest.TestCase):
    def test_flags_big_doc_and_names_biggest_section(self):
        with tempfile.TemporaryDirectory() as d:
            small = Path(d) / "AGENTS.md"
            small.write_text("# A\n\nshort\n", encoding="utf-8")
            big = Path(d) / "HANDOFF.md"
            big.write_text("# H\n\n## Tiny\nx\n\n## Huge\n" + "word " * 8000 + "\n## Mid\n" + "w " * 500, encoding="utf-8")
            o = run("startdocs", str(small), str(big), "--warn", "5000", "--json")
            rows = {Path(r["path"]).name: r for r in json.loads(o)["docs"]}
            self.assertEqual(rows["AGENTS.md"]["flag"], "ok")
            self.assertEqual(rows["HANDOFF.md"]["flag"], "warn")
            self.assertEqual(rows["HANDOFF.md"]["sections"][0]["heading"], "## Huge")

    def test_spill_flag_and_default_discovery(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "ai-docs" / "plans").mkdir(parents=True)
            (Path(d) / "ai-docs" / "plans" / "x-continue-prompt.md").write_text("a" * 120000, encoding="utf-8")
            (Path(d) / "AGENTS.md").write_text("hi", encoding="utf-8")
            o = run("startdocs", "--root", d, "--json")
            rows = {Path(r["path"]).name: r["flag"] for r in json.loads(o)["docs"]}
            self.assertEqual(rows["x-continue-prompt.md"], "spill")
            self.assertEqual(rows["AGENTS.md"], "ok")


class AuditTest(unittest.TestCase):
    def test_audit_counts_use_dumps_and_carry(self):
        def rec(t, content, rid=None):
            m = {"role": t, "content": content}
            if t == "assistant":
                m["usage"] = {"input_tokens": 1}
                m["id"] = rid
            return json.dumps({"type": t, "requestId": rid, "message": m})
        dump = json.dumps([{"i": i} for i in range(3000)])
        lines = [
            rec("assistant", [{"type": "tool_use", "id": "a", "name": "Bash",
                               "input": {"command": "python tw.py note --saved 2k"}}], "r1"),
            rec("user", [{"type": "tool_result", "tool_use_id": "a", "content": "noted"}]),
            rec("assistant", [{"type": "tool_use", "id": "b", "name": "Bash", "input": {"command": "curl x"}}], "r2"),
            rec("user", [{"type": "tool_result", "tool_use_id": "b", "content": dump}]),
            rec("assistant", [{"type": "text", "text": "ok"}], "r3"),
        ]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "proj"
            p.mkdir()
            (p / "s1.jsonl").write_text("\n".join(lines), encoding="utf-8")
            o = json.loads(run("audit", "--root", d, "--parked", "100", "--json", "--rows"))
        t = o["total"]
        self.assertEqual(t["requests"], 3)
        self.assertEqual(t["tw_calls"], 1)
        self.assertEqual(t["note_claims"], 2000)
        self.assertGreater(t["dumps"], 0)
        self.assertEqual(t["parking_saving"], 300)
        self.assertEqual(t["missed_carried"], t["missed_now"] * 1)


class Results(unittest.TestCase):
    """tw.py results: tool output per request by model and effort."""
    def ask(self, i, model, cmd, effort="medium", version="2.1.354", ts="2026-12-22T10:00:00.000Z", name="Bash", **more):
        return line({"type": "assistant", "requestId": "q%s" % i, "timestamp": ts, "version": version, "effort": effort,
                     "message": {"id": "m%s" % i, "model": model, "content": [
                         {"type": "tool_use", "id": "t%s" % i, "name": name, "input": {"command": cmd}}]}, **more})

    def got(self, i, text, ts="2026-12-22T10:00:01.000Z", **more):
        return line({"type": "user", "timestamp": ts, "message": {"content": [
            {"type": "tool_result", "tool_use_id": "t%s" % i, "content": text, **more}]}})

    def folder(self, d, **files):
        for name, text in files.items():
            f = Path(d, "p", *name.split("__")).with_suffix(".jsonl")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
        return d

    def test_lines_asked(self):
        for cmd, want in (("head -20 a.txt", (20, 1)), ("head -n 20 a | tail -5", (25, 2)), ("tail -n5 a", (5, 1)),
                          ("sed -n '10,29p' a", (20, 1)), ('sed -n "1,5p;9,9p;12p" a', (7, 3)), ("sed -n 3,4p a", (2, 1)),
                          ("Get-Content a -TotalCount 50", (50, 1)), ("gc a | Select-Object -Last 7", (7, 1)),
                          ("head -c 300 a", (0, 0)), ("tail -n +20 a", (0, 0)), ("sed -n '/x/,/y/p' a", (0, 0)),
                          ("grep -n x a", (0, 0)), ("ls", (0, 0))):
            self.assertEqual(tw.lines_asked(cmd), want, cmd)

    def test_groups_count_each_request_and_result_once(self):
        a = self.ask(1, "claude-opus-5-6", "sed -n '1,2p' secret-name.txt") + self.got(1, "one" + chr(10) + "two")
        with tempfile.TemporaryDirectory() as d:
            self.folder(d, s1=a + self.ask(1, "claude-opus-5-6", "rerun-7"), s2=a,        # s2 is s1 resumed
                        s1__subagents__x=self.ask(2, "claude-opus-5-6", "ls") + self.got(2, "y" * 40),
                        s3=self.ask(3, "claude-opus-5-6", "", name="Read") + self.got(3, [{"type": "text", "text": "z" * 60}])
                        + self.ask(4, "<synthetic>", "ls") + self.got(4, "w" * 999))
            data = json.loads(run("results", "--root", d, "--days", "0", "--json"))
            text = run("results", "--root", d, "--days", "0")
        rows = {g["where"]: g for g in data["groups"]}
        self.assertEqual(rows["main"]["requests"], 2)
        self.assertEqual(rows["main"]["chars_per_request"], round((7 + 60) / 2))    # the Read counts, the synthetic one does not
        self.assertEqual((rows["main"]["shell_calls"], rows["main"]["mean"], rows["main"]["lines_asked"]), (1, 7, 2))
        self.assertEqual((rows["sub"]["requests"], rows["sub"]["chars_per_request"]), (1, 40))
        self.assertEqual((data["received_of_asked"], data["lone_reads"]), (1.0, 1))
        for private in ("secret-name", "rerun-7", "yyyy"):        # sizes only, no command and no output
            self.assertNotIn(private, text + json.dumps(data))

    def test_kept_out_is_what_a_lower_limit_leaves_in_a_file(self):
        g = {"requests": 1, "chars": 0, "shell": [1000, 9000, 20000], "asked": [], "lone": []}
        r = tw.result_stats(g, 10000)
        self.assertEqual((r["over_limit_pct"], r["kept_out_pct"]), (33, 60))        # 18,000 of 30,000
        self.assertEqual((r["median"], r["mean"], r["p90"], r["lines_asked"]), (9000, 10000, 20000, None))
        r = tw.result_stats(g, 4000)
        self.assertEqual((r["over_limit_pct"], r["kept_out_pct"]), (67, 83))        # 7,000 + 18,000
        self.assertEqual(tw.result_stats({"requests": 0, "chars": 0, "shell": [], "asked": [], "lone": []})["kept_out_pct"], 0)

    def many(self, model, size, effort, version, start, n=100):
        return "".join(self.ask("%s%d" % (start, i), model, "head -%d f" % (size // 10), effort, version)
                       + self.got("%s%d" % (start, i), ("x" * 9 + chr(10)) * (size // 10)) for i in range(n))

    def test_compares_models_only_at_the_same_effort(self):
        with tempfile.TemporaryDirectory() as d:
            self.folder(d, a=self.many("claude-opus-5-5", 100, "low", "2.1.352", "a"),
                        b=self.many("claude-opus-5-5", 200, "medium", "2.1.352", "b"),
                        c=self.many("claude-opus-5-6", 500, "medium", "2.1.354", "c"),
                        e=self.many("claude-opus-5-6", 900, "max", "2.1.354", "e"),
                        f=self.many("claude-sonnet-5-6", 900, "medium", "2.1.354", "f"),
                        g=self.many("claude-opus-5-7", 900, "medium", "2.1.355", "g", n=99))    # too few to compare
            data = json.loads(run("results", "--root", d, "--days", "0", "--json"))
            text = run("results", "--root", d, "--days", "0")
            version = json.loads(run("results", "--root", d, "--days", "0", "--by", "version", "--json"))
        self.assertEqual(data["pairs"], [{"newer": "claude-opus-5-6", "older": "claude-opus-5-5", "effort": "medium",
                                          "where": "main", "ratio": 2.5}])
        self.assertIn("claude-opus-5-6 takes in 2.5x the tool text per request of claude-opus-5-5 (medium effort, "
                      "main session): 500 against 200; a shell command asks for 50 lines against 20", text)
        self.assertIn("got 1.00 of the lines it asked for", text)
        self.assertIn("the agent's choice", text)
        self.assertEqual(version["pairs"], [])          # no model ran on two versions at one effort
        self.assertEqual(version["groups"][0]["version"], "2.1.355")

    def test_compares_versions_of_the_harness(self):
        with tempfile.TemporaryDirectory() as d:
            self.folder(d, a=self.many("claude-opus-5-6", 900, "medium", "2.1.99", "a"),
                        b=self.many("claude-opus-5-6", 300, "medium", "2.1.354", "b"),
                        c=self.many("claude-opus-5-6", 600, "medium", "2.1.355", "c"))
            pairs = json.loads(run("results", "--root", d, "--days", "0", "--by", "version", "--json"))["pairs"]
        self.assertEqual([(p["newer"], p["older"], p["ratio"]) for p in pairs],
                         [("2.1.355 claude-opus-5-6", "2.1.354 claude-opus-5-6", 2.0)])     # 99 sorts before 354

    def test_says_so_when_the_output_is_cut_on_the_way(self):
        cut = "".join(self.ask(i, "claude-opus-5-6", "head -100 f") + self.got(i, ("x" + chr(10)) * 10) for i in range(6))
        failed = "".join(self.ask("f%d" % i, "claude-opus-5-6", "head -100 f") + self.got("f%d" % i, "no such file", is_error=True)
                         for i in range(9))
        with tempfile.TemporaryDirectory() as d:
            self.folder(d, a=cut + failed)
            text = run("results", "--root", d, "--days", "0")
        self.assertIn("got 0.10 of the lines it asked for (median of 6 calls): the output is cut on the way", text)

    def test_window_limit_and_empty_folder(self):
        old, new = "2020-01-01T00:00:00.000Z", "2999-01-01T00:00:00.000Z"
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run("results", "--root", d).strip(), "no requests found")
            self.folder(d, a=self.ask(1, "claude-opus-5-6", "ls", ts=old) + self.got(1, "x" * 10, ts=old)
                        + self.ask(2, "claude-opus-5-6", "ls", ts=new) + self.got(2, "x" * 30, ts=new))
            data = json.loads(run("results", "--root", d, "--days", "5", "--json"))
            self.assertEqual((data["groups"][0]["requests"], data["groups"][0]["mean"]), (1, 30))
            data = json.loads(run("results", "--root", d, "--days", "30000", "--json"))     # a date before 1970
            self.assertEqual(data["groups"][0]["requests"], 2)
            with self.assertRaisesRegex(SystemExit, "at most 36500"):
                run("results", "--root", d, "--days", "1000000")
            self.assertIn("--limit must lie between 4000 and 128000", run("results", "--root", d, "--limit", "2000"))
            with redirect_stdout(io.StringIO()):
                self.assertEqual(tw.main(["results", "--root", d, "--limit", "200000"]), 2)


class Outline(unittest.TestCase):
    def rows(self, ext, *lines):
        return tw.outline("\n".join(lines) + "\n", ext)[0]

    def outline_err(self, *files):
        with tempfile.TemporaryDirectory() as d, redirect_stderr(io.StringIO()) as err:
            for name, body in files:
                Path(d, name).write_bytes(body if isinstance(body, bytes) else body.encode("utf-8"))
            return run("outline", *(str(Path(d, name)) for name, _ in files)), err.getvalue()

    def test_python_is_parsed(self):
        src = ("import x", "async def a():", "    def inner(): pass", "    return 1", "class B:", "    @property",
               "    def c(self):", "        return 2", "if x:", "    def d(): pass")
        self.assertEqual(self.rows(".py", *src), [(2, 4, 0), (5, 8, 0), (7, 8, 1), (10, 10, 0)])

    def test_typescript_declarations_the_keyword_grep_misses(self):
        src = ("export async function a(", "  x: string,", "): Promise<void> {", "  if (x) {", "  }", "}",
               "export const b = async (y: number) => {", "  return y;", "};", "const plain = call((z) => z);",
               "export interface C {", "  d(): void;", "}", "type E = 'x' | 'y';", "app.use = function use(fn) {", "};")
        self.assertEqual([r[:2] for r in self.rows(".ts", *src)], [(1, 6), (7, 9), (11, 13), (14, 14), (15, 16)])

    def test_methods_belong_to_their_class(self):
        src = ("export default class A extends B {", "  x = 1;", "  static async *go() {", "    call(1) {", "  }",
               "  get size(): number { return 1; }", "  #hid(a) {", "    foo(a);", "  }", "  handler = (e) => {", "  };", "}",
               "after(1) {")
        self.assertEqual(self.rows(".ts", *src), [(1, 12, 0), (3, 5, 1), (6, 6, 1), (7, 9, 1), (10, 11, 1)])

    def test_a_type_over_several_lines_and_a_template_string(self):
        src = ("export const Box: React.FC<{", "  a: string;", "}> = ({ a }) => {", "  return `", "<p>", "${a}</p>`;", "};",
               "function next() {", "}")
        self.assertEqual([r[:2] for r in self.rows(".tsx", *src)], [(1, 7), (8, 9)])

    def test_rust_and_go_strings_that_start_further_left(self):
        rust = ("pub(crate) async fn a() {", '    let s = r#"', "fn not_me() {", '"#;', "    done();", "}", "impl A {",
                "    fn b(&self)", "    where", "        T: X,", "    {", "    }", "}")
        self.assertEqual(self.rows(".rs", *rust), [(1, 6, 0), (7, 13, 0), (8, 12, 1)])
        go = ("func (t *Tree) Find() int {", "walk:", "\tfor {", "\t\tx := `", "func no() {", "`", "\t}", "}", "type T struct {", "}")
        self.assertEqual(self.rows(".go", *go), [(1, 8, 0), (9, 10, 0)])

    def test_line_numbers_are_those_of_read_and_grep(self):
        self.assertEqual(self.rows(".js", "// a\x0cb\u2028c", "function f() {", "}"), [(2, 3, 0)])
        text = self.outline_err(("a.js", "class A {\r\n  go() {\r\n  }\r\n}\r\n"))[0]
        self.assertEqual(text.splitlines()[1:], ["1-4 class A", "  2-3 go()"])

    def test_match_counts_and_missing_file(self):
        with tempfile.TemporaryDirectory() as d:
            f, empty = Path(d, "a.go"), Path(d, "b.py")
            f.write_text("func One() {\n}\n\nfunc Two() {\n}\n")
            empty.write_text("")
            text = run("outline", str(f), str(empty), "--match", "two")
            self.assertIn("a.go: 5 lines, 1 of 2 entries\n4-5 func Two()\n", text)
            self.assertIn("b.py: 0 lines, 0 of 0 entries", text)
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
                self.assertEqual(tw.main(["outline", str(Path(d, "gone.py")), str(f)]), 1)
            self.assertIn("gone.py", err.getvalue())

    def test_python_too_deep_for_the_parser(self):
        for body in ("x = ('a'" + " + 'a'" * 3000 + ")\n", "if x:\n    pass\n" + "elif x:\n    pass\n" * 3000):
            text = self.outline_err(("deep.py", body + "def a():\n    pass\n"), ("next.js", "function b() {\n}\n"))[0]
            self.assertRegex(text, r"\d+-\d+ def a\(\)\n.*next.js.*\n1-2 function b\(\)")

    def test_strings_comments_and_templates_in_javascript(self):
        self.assertEqual(self.rows(".js", "function a() {", "  const s = `", "}", "function fake() {", "}", "${x ? `}` : ''}`;",
                                   "  return 1;", "}", "function b() {", "/*", "function old() {", "}", "  */", "  return 1;", "}"),
                         [(1, 8, 0), (9, 15, 0)])
        self.assertEqual(self.rows(".js", "const re = (x) => x === '`';", "function b() {", "  return /[/`]/.test(x) || a / b;",
                                   "}", "function c() {", "}"), [(1, 1, 0), (2, 4, 0), (5, 6, 0)])
        self.assertEqual(self.rows(".tsx", "const A = () => {", "  return <p>it's {/* a", "  b */}", "  </p>;", "};"), [(1, 5, 0)])

    def test_quoted_modules_decorators_and_open_generics(self):
        self.assertEqual(self.rows(".ts", "declare module '@vue/reactivity' {", "  interface A {", "  }", "}",
                                   "declare global {", "}"), [(1, 4, 0), (2, 3, 1), (5, 6, 0)])
        self.assertEqual(self.rows(".ts", "@Injectable({ a: b() }) export class B {", "  @Get('x') find() {", "  }", "  put<", "    T,",
                                   "  >(a: T) {", "  }", "}", "const c =", "  (a) => {", "  };"),
                         [(1, 8, 0), (2, 3, 1), (4, 7, 1), (9, 11, 0)])

    def test_a_glob_in_jsx_text_opens_no_comment(self):
        for tail in ("", "/* real */\n"):
            code = "function A() {\n  return <p>src/*</p>;\n}\nfunction z() {\n  return 3;\n}\n" + tail
            self.assertEqual(tw.outline(code, ".tsx"), ([(1, 3, 0), (4, 6, 0)], True))

    def test_an_entry_goes_on_after_a_bracket_at_its_own_depth(self):
        self.assertEqual(self.rows(".tsx", "function A({", "  a,", "}: P &", "  Q & {", "    b: 1;", "  }) {", "  return a;", "}",
                                   "type X<T> = T extends {", "  a: 1;", "}", "  ? 1", "  : 2;", "const f = ({ a }) =>", "  a;"),
                         [(1, 8, 0), (9, 13, 0), (14, 15, 0)])
        self.assertEqual(self.rows(".ts", "const s = () => `", "  a", "`", "export const h: F<(a: 1) => 2> =", "  (t) => {", "  };",
                                   "class A {", "  @Get(a(b(c()))) m() {", "  }", "}"),
                         [(1, 3, 0), (4, 6, 0), (7, 10, 0), (8, 9, 1)])

    def test_a_reader_that_stops_early(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "a.js")
            f.write_text("function a() {\n}\n" * 20000)
            with subprocess.Popen([sys.executable, tw.__file__, "outline", str(f)], stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
                p.stdout.read(10)
                p.stdout.close()
                self.assertEqual(p.stderr.read(), b"")

    def test_only_a_failed_write_means_that_the_reader_has_gone(self):
        self.assertRaises(tw.ReaderGone, tw.to_stdout, mock.Mock(side_effect=OSError(errno.EINVAL, "x")))
        self.assertRaises(OSError, tw.to_stdout, mock.Mock(side_effect=OSError(errno.ENOSPC, "x")))

    def test_long_lines_stay_quick(self):
        start = time.time()
        for body in ("\\'" * 50000, "x = " + "[/aaaa]" * 140000):
            self.assertEqual(tw.outline(body + "\nfunction z() {\n}\n", ".js"), ([(2, 3, 0)], False))
        for body in ("class A {\n  a: a: " + "=<>" * 6600 + "\n}\n",
                     "const m: Record<string,string> = {" + ",".join('"k":"a=<b>1</b>"' for _ in range(9000)) + "};\n"):
            tw.outline(body, ".ts")
        self.assertLess(time.time() - start, 30)        # not with the square of the length

    def test_an_empty_answer_is_not_a_proof(self):
        self.assertEqual(self.outline_err(("a.ts", "const x = 1;\n"), ("b.cs", "// nothing\n"))[1].count("does not prove"), 2)
        self.assertEqual(self.outline_err(("c.ts", "\n"))[1], "")
        self.assertRegex(self.outline_err(("d.ts", "class A {\r\n}\r\n".encode("utf-16")))[0], "1-2 class A")

    def test_says_when_a_language_has_no_rule(self):
        for name, body in (("a.cs", "public class A\n{\n    public void B()\n    {\n    }\n}\n"),
                           ("old.py", "print 'x'\ndef f():\n    pass\n"), ("e.js", "const a = `;\nfunction b() {\n}\n")):
            text, err = self.outline_err((name, body))
            self.assertIn("1 of 1 entries", text)
            self.assertIn("methods may be missing", err)


if __name__ == "__main__":
    unittest.main()
