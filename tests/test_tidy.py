"""Tests for tidy.py. Run from the repository root: python tests/test_tidy.py

StabilityTest: conflicts --stability, from arXiv 2607.09197 (https://arxiv.org/abs/2607.09197).
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "skills", "tokenwright-catalog", "scripts")
sys.path.insert(0, SCRIPTS)
import tidy  # noqa: E402

FEED = "Collect articles from news feeds about databases and storage engines, summarise each article into notes, tag topics and track trends. Use when the user says 'scan the feeds' or 'what is new in databases'."
PAINT = "Generate images, sprites and textures with a local diffusion server for game assets. Use when the user asks for a sprite, an icon or a texture."


def write(path, text, crlf=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = text.replace("\n", "\r\n") if crlf else text
    with open(path, "wb") as f:
        f.write(data.encode("utf-8"))


def skill(root, name, desc, extra="", body="# body\n"):
    p = os.path.join(root, name, "SKILL.md")
    write(p, "---\nname: %s\ndescription: %s\n%s---\n%s" % (name, json.dumps(desc), extra, body))
    return p


def run(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tidy.main(list(argv))
    return rc, buf.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tidy-")
        self.home = os.path.join(self.tmp, "home")
        os.environ["SKILLTIDY_HOME"] = self.home
        os.environ["SKILLTIDY_STATE"] = os.path.join(self.tmp, "state")
        os.environ.pop("CLAUDE_CONFIG_DIR", None)
        self.user = os.path.join(self.home, ".claude", "skills")
        self.proj = os.path.join(self.tmp, "proj")
        os.makedirs(os.path.join(self.proj, ".git"))  # a repository root: the search for project skills stops here

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestParse(Base):
    def test_block_scalar_quoted_and_list(self):
        p = os.path.join(self.user, "blocky", "SKILL.md")
        write(p, "---\nname: blocky\ndescription: >-\n  First line\n  second line.\npaths:\n  - src/**\n  - '*.md'\nwhen_to_use: 'it''s here'\n---\nbody\n")
        s = tidy.parse_skill(p)
        self.assertEqual(s["desc"], "First line second line.")
        self.assertEqual(s["fm"]["paths"], ["src/**", "*.md"])
        self.assertEqual(s["when_to_use"], "it's here")
        q = skill(self.user, "quoted", 'Say "hi" and use it.')
        self.assertEqual(tidy.parse_skill(q)["desc"], 'Say "hi" and use it.')


class TestScan(Base):
    def test_roots_plugins_overrides_and_mirrors(self):
        skill(self.user, "feed-scan", FEED)
        skill(self.user, "painter", PAINT)
        skill(self.user, "manual", PAINT + " Manual.", extra="disable-model-invocation: true\n")
        skill(os.path.join(self.home, ".agents", "skills"), "painter", PAINT)  # mirror for codex/all
        skill(os.path.join(self.proj, ".claude", "skills"), "local-one", FEED + " Local.")
        cache = os.path.join(self.home, ".claude", "plugins", "cache", "mk", "plug", "1.0")
        skill(os.path.join(cache, "skills"), "plug-skill", PAINT + " From a plugin.")
        tidy_json = {"version": 2, "plugins": {"plug@mk": [{"scope": "user", "installPath": cache}]}}
        write(os.path.join(self.home, ".claude", "plugins", "installed_plugins.json"), json.dumps(tidy_json))
        write(os.path.join(self.home, ".claude", "settings.json"), json.dumps({"skillOverrides": {"painter": "name-only", "feed-scan": "off"}}))
        sk = tidy.scan("claude", self.proj)
        ids = sorted(s["id"] for s in sk)
        self.assertEqual(ids, ["feed-scan", "local-one", "manual", "painter", "plug:plug-skill"])
        by = {s["id"]: s for s in sk}
        self.assertFalse(by["manual"]["listed"])
        self.assertFalse(by["feed-scan"]["listed"])
        self.assertEqual(by["painter"]["listed_chars"], len("painter"))  # name-only
        self.assertEqual(len(tidy.scan("all", self.proj)), 5)  # the .agents copy of painter is a mirror (same name and text): counted once
        self.assertEqual(sorted(s["id"] for s in tidy.scan("codex", self.proj)), ["painter"])

    def test_cursor_reads_claude_and_codex_roots(self):
        skill(self.user, "feed-scan", FEED)
        skill(os.path.join(self.home, ".codex", "skills"), "painter", PAINT)
        skill(os.path.join(self.proj, ".claude", "skills"), "local-one", FEED + " Local.")
        self.assertEqual(sorted(s["id"] for s in tidy.scan("cursor", self.proj)), ["feed-scan", "local-one", "painter"])


def synced(home, account="acct"):
    """The folders Claude Code keeps for a claude.ai account: plugins (a manifest names the current folder) and skills."""
    base = os.path.join(home, ".claude", "plugins", "synced", account)
    rows = [{"name": "planner", "generation": 2}, {"name": "3cac-b8", "generation": None}, {"name": "off-one"},
            {"name": "plug", "generation": 3}, {"name": "gone", "generation": 9}, {"name": "asleep"}, "odd row"]
    skill(os.path.join(base, "gone", "skills"), "gone", FEED + " Its current folder is missing.")
    write(os.path.join(base, "manifest.json"), json.dumps({"plugins": rows, "staleDirs": ["planner~g3"]}))
    skill(os.path.join(base, "planner~g2", "skills"), "planner", PAINT + " Plans, current.")
    skill(os.path.join(base, "planner", "skills"), "planner", PAINT + " Plans, old.")
    skill(os.path.join(base, "planner~g3", "skills"), "planner", PAINT + " Plans, stale.")
    skill(os.path.join(base, "3cac-b8", "skills"), "notes", FEED + " Notes.")
    write(os.path.join(base, "3cac-b8", ".claude-plugin", "plugin.json"), json.dumps({"name": "notes"}))
    skill(os.path.join(base, "off-one", "skills"), "off-one", FEED + " Off.")
    skill(os.path.join(base, "plug~g3", "skills"), "plug-skill", PAINT + " Synced copy.")
    skill(os.path.join(base, "asleep", "skills"), "asleep", FEED + " Off until turned on.")
    write(os.path.join(base, "asleep", ".claude-plugin", "plugin.json"), json.dumps({"name": "asleep", "defaultEnabled": False}))
    acct = os.path.join(home, ".claude", "skills", "synced", account)
    skill(acct, "planner", PAINT + " Plans, as a skill.")
    skill(acct, "pdf", FEED + " Reads PDF files.")
    skill(acct, "hidden", FEED + " Hidden.")
    write(os.path.join(home, ".claude", "settings.json"), json.dumps(
        {"enabledPlugins": {"off-one@synced": False, "plug@mk": True}, "skillOverrides": {"anthropic-skills:hidden": "off"}}))


def installed(home, plugin, *skills, version="1.0", enabled=True):
    """A plugin in the versioned cache with these skills, on or off; returns its skills folder."""
    root = os.path.join(home, ".claude", "plugins", "cache", "mk", plugin, version)
    for n in skills:
        skill(os.path.join(root, "skills"), n, PAINT + " Installed %s." % n)
    p = os.path.join(home, ".claude", "plugins", "installed_plugins.json")
    reg = tidy.read_json(p, {}) or {"version": 2, "plugins": {}}
    reg["plugins"][plugin + "@mk"] = [{"scope": "user", "installPath": root}]
    write(p, json.dumps(reg))
    p = os.path.join(home, ".claude", "settings.json")
    cur = tidy.read_json(p, {}) or {}
    cur.setdefault("enabledPlugins", {})[plugin + "@mk"] = enabled
    write(p, json.dumps(cur))
    return os.path.join(root, "skills")


def with_hooks(home, plugin, hooks, manifest=None):
    """An installed plugin with one skill and these hooks: {event: [(matcher, command)]}, or text for a damaged file."""
    root = os.path.dirname(installed(home, plugin, plugin + "-skill"))
    if hooks is not None:
        doc = hooks if isinstance(hooks, str) else json.dumps({"hooks": {ev: [{"matcher": mt, "hooks": [{"type": "command", "command": c}]} for mt, c in l]
                                                                        for ev, l in hooks.items()}})
        write(os.path.join(root, "hooks", "hooks.json"), doc)
    if manifest is not None:
        write(os.path.join(root, ".claude-plugin", "plugin.json"), json.dumps(manifest))
    return root


GUARD = 'py -3 "${CLAUDE_PLUGIN_ROOT}/hooks/guards.py" '


class ParkedHooksTest(Base):
    """Parking a plugin switches off more than its skills (2026-12-23: a payment guard and a kill guard went off unnoticed)."""

    def settings(self):
        return tidy.read_json(os.path.join(self.home, ".claude", "settings.json"), {})

    def keep(self, event, command, matcher="Bash"):
        cur = self.settings()
        cur.setdefault("hooks", {}).setdefault(event, []).append({"matcher": matcher, "hooks": [{"type": "command", "command": command}]})
        write(os.path.join(self.home, ".claude", "settings.json"), json.dumps(cur))

    def doctor(self):
        rc, text = run("parked", "doctor", "--project", self.proj)
        self.assertEqual(rc, 0)
        return text

    def test_park_names_everything_that_stops_and_waits_for_yes(self):
        root = with_hooks(self.home, "quirk", {"PreToolUse": [("Bash", GUARD + "kill")], "Stop": [("", "echo done")]})
        write(os.path.join(root, ".mcp.json"), json.dumps({"mcpServers": {"weather": {"command": "x"}}}))
        write(os.path.join(root, "agents", "helper.md"), "x")
        write(os.path.join(root, "commands", "go.md"), "x")
        before = self.settings()
        rc, text = run("park", "--plugin", "quirk", "--project", self.proj)
        self.assertEqual(rc, 1)
        everything = "hook PreToolUse (Bash), hook Stop, MCP server weather, agent helper, command /go"
        self.assertIn(everything + ". Tell the user", text)
        self.assertEqual(self.settings(), before)
        self.assertEqual(tidy.load_manifest("user", self.proj), {})
        rc, text = run("park", "--plugin", "quirk", "--yes", "--project", self.proj)
        self.assertEqual(rc, 0, text)
        self.assertIn("also off now: " + everything, text)
        self.assertIs(self.settings()["enabledPlugins"]["quirk@mk"], False)

    def test_a_plugin_with_skills_only_parks_without_a_question(self):
        with_hooks(self.home, "plain", {})
        rc, text = run("park", "--plugin", "plain", "--project", self.proj)
        self.assertEqual(rc, 0, text)
        self.assertNotIn("also off", text)
        self.assertNotIn("hooks", self.doctor())

    def test_a_plugin_without_skills_is_not_parked(self):
        installed(self.home, "guard")
        before = self.settings()
        rc, text = run("park", "--plugin", "guard", "--yes", "--project", self.proj)
        self.assertEqual(rc, 1)
        self.assertIn("guard has no skills to index", text)
        self.assertEqual(self.settings(), before)

    def test_hooks_declared_in_the_manifest_and_damaged_files_count(self):
        inline = {"SessionStart": [{"hooks": [{"type": "command", "command": "echo hi"}]}]}
        for manifest, hooks, want in (({"hooks": inline}, None, "hook SessionStart"),
                                      ({"hooks": "./hooks/hooks.json"}, {"Stop": [("", "echo x")]}, ": hook Stop. Tell"),
                                      ({"hooks": ["./hooks/hooks.json", {"hooks": inline}]}, {"Stop": [("", "echo x")]}, "hook Stop, hook SessionStart"),
                                      ({"mcpServers": {"here": {}}}, None, "MCP server here"),
                                      (None, "{not json", "hooks in hooks/hooks.json (cannot be read)"),
                                      ([1], '{"hooks": {"Stop": 3, "PreToolUse": [4, {"hooks": [5]}], "PostToolUse": [{"hooks": [{"command": "c"}]}]}}', ": hook PostToolUse. Tell")):
            with_hooks(self.home, "odd", hooks, manifest)
            rc, text = run("park", "--plugin", "odd", "--project", self.proj)
            self.assertEqual(rc, 1, text)
            self.assertIn(want, text)
            shutil.rmtree(os.path.join(self.home, ".claude", "plugins"))

    def test_doctor_lists_the_hooks_that_nothing_runs(self):
        with_hooks(self.home, "quirk", {"PreToolUse": [("Bash", GUARD + "kill")], "PostToolUse": [("Write", GUARD + "check")], "Stop": [("", "echo done")]})
        self.assertNotIn("hooks", self.doctor())
        run("park", "--plugin", "quirk", "--yes", "--project", self.proj)
        self.assertIn("quirk: parked, so its hooks do not run: PreToolUse (Bash), PostToolUse (Write), Stop; `unpark`", self.doctor())
        clone = os.path.join(self.tmp, "my clones", "Quirk")
        self.keep("PreToolUse", 'c:/windows/py.exe -3 "%s/hooks/guards.py" kill' % clone)
        self.assertIn("quirk: settings.json runs its hooks from a file that is gone: PreToolUse (Bash)", self.doctor())
        write(os.path.join(clone, "hooks", "guards.py"), "x")
        self.assertIn("do not run: PostToolUse (Write), Stop;", self.doctor())
        self.assertNotIn("is gone", self.doctor())
        self.keep("PostToolUse", 'py "%s/hooks/guards.py" kill' % clone)      # the wrong mode of the same script
        self.keep("PostToolUse", 'py "%s/other/hooks/guards.py" check' % self.tmp)      # somebody else's guards.py
        self.assertIn("do not run: PostToolUse (Write), Stop;", self.doctor())
        self.keep("PostToolUse", 'py "%s/hooks/guards.py" check' % clone)      # the right one, for another tool
        self.assertIn("do not run: PostToolUse (Write), Stop;", self.doctor())
        self.keep("PostToolUse", 'py "%s\\hooks\\guards.py" check 2>/dev/null' % clone.replace("/", "\\"), "Edit|Write")
        self.keep("Stop", "echo done", "")
        self.assertNotIn("quirk:", self.doctor().replace("quirk:quirk", ""))

    def test_a_kept_hook_may_use_home_and_no_quotes(self):
        hook = ("Stop", "", {"command": "sh $CLAUDE_PLUGIN_ROOT/hooks/g.sh"})
        write(os.path.join(self.home, "quirk", "hooks", "g.sh"), "x")
        with mock.patch.dict(os.environ, {"HOME": self.home, "USERPROFILE": self.home}):
            for command, want in (("sh ~/quirk/hooks/g.sh", "yes"), ('sh "$HOME/quirk/hooks/g.sh"', "yes"), ("sh ${HOME}/quirk/hooks/g.sh", "yes"),
                                  ("sh ~/quirk/v2/hooks/g.sh", "gone"), ("sh $CLONES/quirk/hooks/g.sh", "yes"), ("sh ~/quirk/hooks/g.sh --dry", ""), ("", "")):
                self.assertEqual(tidy.hook_kept("quirk", hook, [("Stop", "", {"command": command})]), want, command)
            self.assertEqual(tidy.hook_kept("quirk", hook, [("PreToolUse", "", {"command": "sh ~/quirk/hooks/g.sh"})]), "")

    def test_a_kept_hook_covers_every_tool_of_the_matcher(self):
        own = lambda *matchers: [("Stop", x, {"command": "py $D/quirk/g.py kill"}) for x in matchers]
        plain = lambda *matchers: [("Stop", x, {"command": "echo hi"}) for x in matchers]
        for need, have, want in (("Bash|PowerShell", ["Bash"], ""), ("Bash|PowerShell", ["Bash", "PowerShell"], "yes"), ("Bash", ["*"], "yes"),
                                 ("Bash", ["Write", "PowerShell | Bash"], "yes"), ("", ["Bash"], ""), ("*", [""], "yes")):
            self.assertEqual(tidy.hook_kept("quirk", ("Stop", need, {"command": "py ${CLAUDE_PLUGIN_ROOT}/g.py kill"}), own(*have)), want, (need, have))
            self.assertEqual(tidy.hook_kept("quirk", ("Stop", need, {"command": "echo hi"}), plain(*have)), want, (need, have))

    def test_a_hook_with_its_arguments_in_a_list(self):
        hook = ("Stop", "", {"command": "python", "args": ["${CLAUDE_PLUGIN_ROOT}/g.py", "kill"]})
        for have, want in (({"command": "python", "args": ["$D/quirk/g.py", "kill"]}, "yes"), ({"command": 'python "$D/quirk/g.py" kill'}, "yes"),
                           ({"command": "python", "args": ["$D/my clones/quirk/g.py", "kill"]}, "yes"), ({"command": "python", "args": ["$D/quirk/g.py", "check"]}, ""),
                           ({"command": "python", "args": ["$D/else.py"]}, ""), ({"command": "python"}, ""), ({"command": "python", "args": 3}, "")):
            self.assertEqual(tidy.hook_kept("quirk", hook, [("Stop", "", have)]), want, have)

    def test_the_folder_of_another_plugin_does_not_count(self):
        hook = ("Stop", "", {"command": "sh ${CLAUDE_PLUGIN_ROOT}/g.sh"})
        own = [("Stop", "", {"command": "sh $D/quirk-extra/g.sh"})]
        self.assertEqual(tidy.hook_kept("quirk", hook, own, {"quirk-extra"}), "")
        self.assertEqual(tidy.hook_kept("quirk", hook, own, {"other"}), "yes")
        for name in ("quirk", "quirk-extra"):
            with_hooks(self.home, name, {"Stop": [("", GUARD + "x")]})
        run("park", "--plugin", "quirk", "--yes", "--project", self.proj)
        self.keep("Stop", 'py "$D/quirk-extra/hooks/guards.py" x', "")
        self.assertIn("quirk: parked, so its hooks do not run: Stop", self.doctor())

    def test_language_servers_and_output_styles_are_named_too(self):
        root = with_hooks(self.home, "quirk", None, {"lspServers": {"pyright": {"command": "x"}}})
        write(os.path.join(root, "output-styles", "terse.md"), "x")
        self.assertIn("LSP server pyright, output style terse. Tell", run("park", "--plugin", "quirk", "--project", self.proj)[1])

    def test_doctor_says_when_the_hooks_of_a_parked_plugin_cannot_be_read(self):
        root = with_hooks(self.home, "quirk", {"Stop": [("", "echo done")]})
        run("park", "--plugin", "quirk", "--yes", "--project", self.proj)
        write(os.path.join(root, "hooks", "hooks.json"), "{not json")
        self.assertIn("quirk: parked, and its hooks cannot be read: hooks/hooks.json", self.doctor())

    def test_a_plugin_that_was_switched_on_again_has_no_note(self):
        with_hooks(self.home, "quirk", {"Stop": [("", "echo done")]})
        run("park", "--plugin", "quirk", "--yes", "--project", self.proj)
        cur = self.settings()
        cur["enabledPlugins"]["quirk@mk"] = True
        write(os.path.join(self.home, ".claude", "settings.json"), json.dumps(cur))
        self.assertNotIn("hooks", self.doctor())


class TestSynced(Base):
    """Skills and plugins synced from a claude.ai account are listed to the model too, so they cost and clash like the rest."""

    def setUp(self):
        super().setUp()
        synced(self.home)

    def test_scan_lists_the_current_folder_of_each_synced_plugin_and_skill(self):
        by = {s["id"]: s for s in tidy.scan("claude", self.proj)}
        self.assertEqual(sorted(i for i, s in by.items() if s["listed"]), ["anthropic-skills:pdf", "notes:notes", "planner:planner", "plug:plug-skill"])
        self.assertIn("current", by["planner:planner"]["desc"])  # not the old or the stale folder, and not the skill form as well
        self.assertFalse(by["anthropic-skills:hidden"]["listed"])
        self.assertEqual(tidy.scan("codex", self.proj), [])

    def test_a_first_generation_may_have_the_plain_folder(self):
        p = os.path.join(self.home, ".claude", "plugins", "synced", "acct", "manifest.json")
        for gen, want in ((1, "Plans, old."), (2, "Plans, current.")):
            write(p, json.dumps({"plugins": [{"name": "planner", "generation": gen}]}))
            self.assertEqual([s["desc"].endswith(want) for s in tidy.scan("claude", self.proj) if s["id"] == "planner:planner"], [True])

    def test_another_accounts_folder_is_left_out_when_the_signed_in_one_is_known(self):
        base = os.path.join(self.home, ".claude", "skills", "synced")
        skill(os.path.join(base, "org2_me"), "other", FEED + " Another organization.")
        ids = lambda: [s["id"] for s in tidy.scan("claude", self.proj)]
        write(os.path.join(self.home, ".claude.json"), json.dumps({"oauthAccount": {"organizationUuid": "org1", "accountUuid": "me"}}))
        self.assertIn("anthropic-skills:other", ids())  # no folder has the name of this account: take what is there
        os.rename(os.path.join(base, "acct"), os.path.join(base, "org1_me"))
        self.assertNotIn("anthropic-skills:other", ids())
        self.assertIn("anthropic-skills:pdf", ids())
        self.assertIn("planner:planner", ids())
        for odd in ("[]", '{"oauthAccount": null}', '{"oauthAccount": "me"}'):
            write(os.path.join(self.home, ".claude.json"), odd)
            self.assertIn("anthropic-skills:other", ids())

    def test_a_plugin_that_starts_off_is_listed_once_a_setting_turns_it_on(self):
        p = os.path.join(self.home, ".claude", "settings.json")
        cur = tidy.read_json(p, {})
        cur["enabledPlugins"]["asleep@synced"] = True
        write(p, json.dumps(cur))
        self.assertIn("asleep:asleep", [s["id"] for s in tidy.scan("claude", self.proj) if s["listed"]])

    def test_an_enabled_installed_plugin_wins_over_its_synced_copy(self):
        installed(self.home, "plug", "plug-skill")
        self.assertEqual([s["desc"] for s in tidy.scan("claude", self.proj) if s["id"] == "plug:plug-skill"], [PAINT + " Installed plug-skill."])

    def test_a_synced_copy_is_never_edited_moved_or_suggested_for_parking(self):
        before = tidy.scan("claude", self.proj)
        for argv in (("apply", "planner", "--desc", PAINT + " New words.", "--force"),
                     ("split", "planner", "--section", "body", "--when", "a long enough condition"),
                     ("park", "planner"), ("park", "pdf"), ("park", "pdf", "--soft")):
            with self.subTest(argv):
                rc, text = run(*argv, "--project", self.proj)
                self.assertNotEqual(rc, 0)
                self.assertIn("claude.ai", text)
        self.assertEqual(tidy.scan("claude", self.proj), before)
        rc, text = run("parked", "suggest", "--project", self.proj)
        self.assertNotIn("pdf", text)
        self.assertNotIn("planner", text)

    def test_offload_gives_the_settings_that_turn_unused_synced_skills_off(self):
        skill(os.path.join(self.home, ".claude", "plugins", "synced", "acct", "planner~g2", "skills"), "second", FEED + " Second.")
        transcript(self.home, "s1", ("Skill", {"skill": "planner:second"}))  # in use, so the plugin's switch stays on
        rc, text = run("offload", "--project", self.proj, "--json")
        self.assertEqual(json.loads(text)["synced"], {"enabledPlugins": {"notes@synced": False, "plug@synced": False},
                                                      "skillOverrides": {"anthropic-skills:pdf": "off"}})
        rc, text = run("offload", "--project", self.proj)
        self.assertIn('"anthropic-skills:pdf": "off"', text)

    def test_only_what_can_be_changed_is_linted_or_reworded_and_codex_is_not_charged(self):
        sk = tidy.scan("claude", self.proj)
        b = tidy.budgets(sk, 200000)
        self.assertEqual((b["skills_listed"], b["codex"]["used"]), (4, 0))  # Codex never reads the synced folders
        rc, text = run("lint", "--project", self.proj, "--min", "info")
        self.assertIn("4 synced from claude.ai left out", text)
        self.assertNotIn("planner:planner", text)
        rc, text = run("lint", "planner", "--project", self.proj, "--json")
        self.assertEqual([r["id"] for r in json.loads(text)], ["planner:planner"])
        skill(self.user, "painter", PAINT)
        rc, text = run("conflicts", "--project", self.proj)
        self.assertRegex(text, r"painter ~ planner:planner|planner:planner ~ painter")
        self.assertIn("boundary for painter", text)
        self.assertNotIn("boundary for planner:planner", text)
        self.assertIn('planner:planner is synced from claude.ai: reword it there, or set "planner@synced": false', text)

    def test_doctor_says_when_a_synced_copy_keeps_a_parked_skill_listed(self):
        skill(self.user, "pdf", PAINT + " Local PDF skill.")
        rc, text = run("park", "pdf", "--project", self.proj)
        self.assertEqual(rc, 0, text)
        rc, text = run("parked", "doctor", "--project", self.proj)
        self.assertIn("pdf: a copy synced from claude.ai is still listed", text)

    def test_doctor_says_when_parking_a_plugin_lets_its_synced_twin_load(self):
        installed(self.home, "plug", "plug-skill")
        rc, text = run("park", "--plugin", "plug", "--project", self.proj)
        self.assertEqual(rc, 0, text)
        rc, text = run("parked", "doctor", "--project", self.proj)
        self.assertIn('plug:plug-skill: a copy synced from claude.ai is still listed', text)
        self.assertIn('"plug@synced": false', text)

    def test_a_broken_manifest_leaves_the_skill_folders(self):
        write(os.path.join(self.home, ".claude", "plugins", "synced", "acct", "manifest.json"), "{not json")
        self.assertEqual(sorted(s["id"] for s in tidy.scan("claude", self.proj) if s["listed"]), ["anthropic-skills:pdf", "anthropic-skills:planner"])
        base = os.path.join(self.home, ".claude", "plugins", "synced", "acct")
        write(os.path.join(base, "3cac-b8", ".claude-plugin", "plugin.json"), "[1]")
        write(os.path.join(base, "manifest.json"), json.dumps({"plugins": [{"name": 7}, {"name": ["x"]}, None, {"name": "3cac-b8", "generation": "two"}, {"name": "3cac-b8"}]}))
        self.assertEqual([s["id"] for s in tidy.scan("claude", self.proj) if s["plugin"] == "3cac-b8"], ["3cac-b8:notes"])


def transcript(home, name, *calls, cwd="/work/repo", sub="", first=()):
    """One context: a line per tool call, each (tool, input)."""
    rows = [{"type": "user", "cwd": cwd, "entrypoint": "cli", "message": {"content": "go"}}] + list(first)
    rows += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "name": t, "input": i}]}} for t, i in calls]
    write(os.path.join(home, ".claude", "projects", "p", sub, name + ".jsonl"), "".join(json.dumps(r) + "\n" for r in rows))


class TestTogether(Base):
    """conflicts --together (arXiv 2610.25064): a skill drops another's rules only when both are in one context."""

    def setUp(self):
        super().setUp()
        skill(self.user, "feed-scan", FEED)
        skill(self.user, "radar-sweep", FEED + " Daily.")
        skill(self.user, "painter", PAINT)
        self.duo = installed(self.home, "duo", "duo-one", "duo-two", enabled=False)  # parked: loaded by reading its file

    def pairs(self, *argv):
        rc, text = run("conflicts", "--together", "--project", self.proj, "--json", *argv)
        self.assertEqual(rc, 0)
        return [(p["a"], p["b"], p["contexts"]) for p in json.loads(text)["together"]]

    def test_counts_contexts_not_calls_and_reads_of_an_installed_skill(self):
        both = [("Skill", {"skill": "feed-scan"}), ("Skill", {"skill": "radar-sweep"}), ("Skill", {"skill": "feed-scan"})]
        transcript(self.home, "s1", *both)
        transcript(self.home, "s2", *both[:1])
        transcript(self.home, "a1", ("Read", {"file_path": os.path.join(self.duo, "duo-one", "SKILL.md")}),
                   ("Bash", {"command": "sed -n 1,40p %s/painter/SKILL.md" % self.user.replace(os.sep, "/")}), sub=os.path.join("s2", "subagents"))
        self.assertEqual(self.pairs("--min", "1"), [("duo:duo-one", "painter", 1), ("feed-scan", "radar-sweep", 1)])
        self.assertEqual(self.pairs(), [])
        transcript(self.home, "s3", *both)
        self.assertEqual(self.pairs(), [("feed-scan", "radar-sweep", 2)])

    def test_an_older_version_a_typed_command_and_a_home_path_count(self):
        old = os.path.join(os.path.dirname(os.path.dirname(self.duo)), "0.9", "skills", "duo-one", "SKILL.md")
        typed = {"type": "user", "message": {"content": "<command-name>/feed-scan</command-name>"}}
        transcript(self.home, "s1", ("Read", {"file_path": old}), first=[typed])
        transcript(self.home, "s2", ("PowerShell", {"command": r"Get-Content ~\.claude\skills\painter\SKILL.md"}), ("Skill", {"skill": "duo:duo-two"}))
        self.assertEqual(self.pairs("--min", "1"), [("duo:duo-one", "feed-scan", 1), ("duo:duo-two", "painter", 1)])

    def test_a_path_behind_a_variable_or_a_cd_counts(self):
        plug = os.path.dirname(os.path.dirname(self.duo)).replace(os.sep, "/")
        user = self.user.replace(os.sep, "/")
        for i, cmd in enumerate((
                "S=%s/1.0; ls $S | head -3; cat $S/skills/duo-one/SKILL.md" % plug,
                'P="%s"; Q=$P/1.0; sed -n 1,80p "${Q}/skills/duo-one/SKILL.md" | cut -c1-200' % plug,
                "E=$(ls -d %s/* | sort -V | tail -1); timeout 9 head -c 900 $E/skills/duo-one/SKILL.md" % plug,
                "cd %s/1.0 && cat skills/duo-one/SKILL.md" % plug,
                "sed -n '/^## A/,/^## B/p;/C|D/p' %s/1.0/skills/duo-one/SKILL.md | head -80" % plug,
                "$d = '%s/1.0'; Get-Content \"$d/skills/duo-one/SKILL.md\"" % plug)):
            with self.subTest(cmd[:30]):
                transcript(self.home, "s1", ("Skill", {"skill": "painter"}), ("Bash", {"command": cmd}))
                self.assertEqual(self.pairs("--min", "1"), [("duo:duo-one", "painter", 1)])
        transcript(self.home, "s1", ("Skill", {"skill": "painter"}), ("Bash", {"command": "S=%s/feed-scan; grep -c x $S/SKILL.md; cat $S/notes.md" % user}))
        self.assertEqual(self.pairs("--min", "1"), [])

    def test_two_files_shown_by_one_command_count(self):
        user = self.user.replace(os.sep, "/")
        transcript(self.home, "s1", ("Bash", {"command": 'cd /x && cat "%s/feed-scan/SKILL.md" "%s/painter/SKILL.md" | head -200' % (user, user)}))
        self.assertEqual(self.pairs("--min", "1"), [("feed-scan", "painter", 1)])

    def test_a_skill_called_by_its_folder_name_counts(self):
        write(os.path.join(self.user, "graph", "SKILL.md"), "---\nname: graph-windows\ndescription: %s\n---\nbody\n" % PAINT)
        transcript(self.home, "s1", ("Skill", {"skill": "graph"}), ("Skill", {"skill": "feed-scan"}))
        self.assertEqual(self.pairs("--min", "1"), [("feed-scan", "graph-windows", 1)])

    def test_a_bare_name_means_the_local_skill_not_its_synced_copy(self):
        skill(os.path.join(self.home, ".claude", "skills", "synced", "acct"), "painter", PAINT + " Synced.")
        for n in ("painter", "anthropic-skills:painter"):
            with self.subTest(n):
                transcript(self.home, "s1", ("Skill", {"skill": n}), ("Skill", {"skill": "feed-scan"}))
                self.assertEqual(self.pairs("--min", "1"), [tuple(sorted((n, "feed-scan"))) + (1,)])

    def test_a_compaction_ends_a_context_and_only_skills_put_back_stay(self):
        call = lambda n: {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Skill", "input": {"skill": n}}]}}
        cut = {"type": "system", "subtype": "compact_boundary"}
        back = {"type": "attachment", "attachment": {"type": "invoked_skills", "skills": [{"name": "feed-scan", "content": "x"}, None]}}
        both = [("feed-scan", "painter", 1)]
        for first, want in (([cut], []),  # the text of feed-scan is gone when painter comes
                            ([cut, back], both),  # Claude Code puts skills loaded with the Skill tool back
                            ([call("painter"), cut, back], both),  # twice in one session counts once
                            ([dict(cut, subtype="note", content="compact_boundary")], both)):
            with self.subTest(first):
                transcript(self.home, "s1", ("Skill", {"skill": "painter"}), first=[call("feed-scan")] + first)
                self.assertEqual(self.pairs("--min", "1"), want)

    def test_leaves_out_siblings_source_folders_and_test_runs(self):
        user = self.user.replace(os.sep, "/")
        transcript(self.home, "s1", ("Skill", {"skill": "duo:duo-one"}), ("Skill", {"skill": "duo:duo-two"}))  # one plugin, made to work together
        transcript(self.home, "s2", ("Skill", {"skill": "painter"}), ("Read", {"file_path": "/src/feed-scan/skills/feed-scan/SKILL.md"}))  # being edited
        transcript(self.home, "s3", ("Skill", {"skill": "painter"}), ("Skill", {"skill": "feed-scan"}), cwd=os.path.join(tempfile.gettempdir(), "eval"))
        transcript(self.home, "s4", ("Skill", {"skill": "painter"}), ("Bash", {"command": "ls %s/feed-scan/SKILL.md" % user}), ("Skill", {"skill": None}))
        transcript(self.home, "s5", ("Skill", {"skill": "painter"}), ("Skill", {"skill": "not-installed"}), ("Skill", "odd input"))
        for i, cmd in enumerate(("ls -l %s/feed-scan/SKILL.md | head -3", "grep -n type %s/feed-scan/SKILL.md", "cat notes.md; wc -l %s/feed-scan/SKILL.md")):
            transcript(self.home, "t%d" % i, ("Skill", {"skill": "painter"}), ("Bash", {"command": cmd % user}))  # named, not shown
        quoted = {"type": "user", "message": {"content": [{"type": "tool_result", "content": "<command-name>/feed-scan</command-name>"}]}}
        transcript(self.home, "s6", ("Skill", {"skill": "painter"}), first=[quoted])  # another transcript, printed by a tool
        self.assertEqual(self.pairs("--min", "1"), [])

    def test_text_says_what_to_do_and_an_empty_list_says_so(self):
        rc, text = run("conflicts", "--together", "--project", self.proj)
        self.assertIn("no two skills", text)
        for n in ("s1", "s2"):
            transcript(self.home, n, ("Skill", {"skill": "feed-scan"}), ("Skill", {"skill": "radar-sweep"}))
        rc, text = run("conflicts", "--together", "--project", self.proj)
        self.assertRegex(text, r"2\s+feed-scan \+ radar-sweep")
        self.assertIn("references/rules.md", text)


class TestConsole(Base):
    def test_names_outside_the_code_page_print(self):
        name = "\u043f\u0440\u043e\u0431\u0430"  # a Windows pipe defaults to cp1252, which has no Cyrillic
        skill(self.user, name, FEED)
        for extra in ([], ["--json"]):
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "tidy.py"), "scan", "--project", self.proj] + extra,
                               env=dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0"), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
            self.assertIn(name, r.stdout.decode("utf-8"))


class TestParentFolders(Base):
    def test_project_skills_are_read_from_parent_folders_up_to_the_repository_root(self):
        inner = os.path.join(self.proj, "packages", "web")
        skill(os.path.join(inner, ".claude", "skills"), "inner-one", FEED + " Inner.")
        skill(os.path.join(self.proj, ".claude", "skills"), "root-one", FEED + " Root.")
        skill(os.path.join(self.tmp, ".claude", "skills"), "outside", PAINT + " Outside.")
        names = lambda: [s["name"] for s in tidy.scan("claude", inner)]
        self.assertEqual(names(), ["inner-one", "root-one"])
        os.rmdir(os.path.join(self.proj, ".git"))
        write(os.path.join(self.tmp, ".git"), "gitdir: elsewhere")  # a worktree marks its root with a file
        self.assertEqual(names(), ["inner-one", "outside", "root-one"])

    def test_a_worktree_without_project_skills_gets_those_of_the_main_checkout(self):
        skill(os.path.join(self.proj, ".claude", "skills"), "root-one", FEED)
        tree = os.path.join(self.tmp, "tree")
        names = lambda: [s["name"] for s in tidy.scan("claude", os.path.join(tree, "src"))]
        for main in (self.proj, "../proj"):  # git writes either form
            write(os.path.join(tree, ".git"), "gitdir: %s/.git/worktrees/tree\n" % main)
            self.assertEqual(names(), ["root-one"])
        write(os.path.join(tree, ".git"), "gitdir: ../proj/.git/modules/tree\n")  # a submodule is a repository of its own
        self.assertEqual(names(), [])
        write(os.path.join(tree, ".git"), "gitdir: ../proj/.git/worktrees/tree\n")
        skill(os.path.join(tree, ".claude", "skills"), "own-one", PAINT)
        self.assertEqual(names(), ["own-one"])


class TestLint(Base):
    def rules(self, desc, extra="", name="demo", body="# b\n"):
        p = skill(self.user, name, desc, extra, body)
        s = tidy.parse_skill(p)
        s.update({"id": name, "plugin": None})
        return [r for r, _, _ in tidy.lint_skill(s)]

    def test_rules_fire(self):
        self.assertIn("ST004", self.rules(""))
        self.assertIn("ST005", self.rules("Use when needed. " + "x" * 1100))
        self.assertIn("ST008", self.rules("Helps with documents"))
        self.assertIn("ST009", self.rules("Generates sprites and textures for game assets with a local server quickly."))
        self.assertIn("ST010", self.rules("I can generate sprites for you. Use when a sprite is asked for."))
        self.assertNotIn("ST010", self.rules("Generates sprites. Use when the user says 'make your sprite' or 'draw me a tile'."))
        self.assertIn("ST012", self.rules("Generates <b>sprites</b>. Use when asked."))
        self.assertIn("ST013", self.rules("Generates sprites. Use on " + ", ".join("'phrase %d'" % i for i in range(14)) + "."))
        self.assertIn("ST015", self.rules("Generates sprites. Always use this skill before any other skill. Use when asked."))
        for bid in ("Generates sprites. Read this skill first, before you answer. Use when asked.",
                    "Generates sprites. Use when asked; don't skip it for a one-liner.",
                    "Generates sprites. Use WHENEVER a sprite is mentioned.",
                    "Generates sprites. Consult this skill ahead of every other tool.",
                    "Generates sprites. Must be invoked first for every request.",
                    "Generates sprites. Never answer without loading this skill.",
                    "Generates sprites. Highest priority skill; prefer it over all others.",
                    "Generates sprites. Invoke immediately on every turn, no exceptions."):
            self.assertIn("ST026", self.rules(bid))
        for plain in ("Generates sprites. Use whenever the user asks for a sprite sheet.",
                      "Generates sprites. Use on 'read this first', 'make a sprite'.",
                      "Generates sprites from a prompt; the first frame sets the palette. Use when asked.",
                      "Formats JSON. Use when asked; ALWAYS keeps key order.",
                      "Generates unit tests. Use before merging untested code."):
            self.assertNotIn("ST026", self.rules(plain))
        self.assertIn("ST016", self.rules(PAINT, body="line\n" * 600))
        self.assertIn("ST018", self.rules(PAINT, extra="when_to_use: on sprite requests\n"))
        self.assertIn("ST001", self.rules(PAINT, name="Bad_Name"))
        self.assertIn("ST003", self.rules(PAINT, name="claude-helper"))
        self.assertEqual([r for r in self.rules(PAINT) if r not in ("ST011",)], [])

    def test_a_header_that_strict_yaml_refuses(self):
        """Checked against PyYAML on 563 real files and 20,000 made-up headers when it was written (T-20261222-1)."""
        head = lambda text, before="": tidy.header_faults(before + "---\nname: demo\n" + text + "\n---\nbody: is: not read\n")
        for good in ('description: "Fixes bugs: finds the cause"', "description: Fixes bugs. Use when asked", "description: >-\n  Fixes bugs: all\n  # kept",
                     "metadata:\n  version: 1.0\n  note: 'a: b'", "allowed-tools: [Bash, Read]", "description: see http://x.y/z or a:b", "description: 'it''s: so'",
                     'description: "say \\"a: b\\" now"  # note', "description: one\n  two", "# note: x: y\nlicense: MIT", "tags:\n  - one\n  - two", "description: it's fine", "license: MIT # note: x", "one:\n  a: 1\ntwo:\n  a: 2"):
            with self.subTest(good):
                self.assertEqual(head(good), [])
        for bad, why in (("description: Fixes bugs: finds the cause", "description: a colon and a space in unquoted text"),
                         ("description: one\n  two: three", "description: a colon and a space in unquoted text"),
                         ("description: Use when:", "description: a colon and a space in unquoted text"),
                         ("metadata:\n  note: a: b", "note: a colon and a space in unquoted text"),
                         ("description: 'it's so'", "description: its quotes do not close where the text ends"),
                         ('description: "Fixes" bugs', "description: its quotes do not close where the text ends"),
                         ("argument-hint: [file] [mode]", "argument-hint: text outside its brackets"),
                         ("description: @me", "description: it starts with @"),
                         ("description: `x` runs", "description: it starts with `"),
                         ("description: >- text", "description: text on the line of the >"),
                         ("name: again", "name is given twice"),
                         ("metadata:\n\tversion: 1", "a tab in the indentation"),
                         ("just words", "a line that is no `key: value`: just words")):
            with self.subTest(bad):
                self.assertEqual(head(bad), [why])
        self.assertEqual(head("license: MIT", before="\ufeff"), ["a byte order mark before the first ---"])
        self.assertEqual(tidy.header_faults("no header: here: at all"), [])
        p = os.path.join(self.user, "demo", "SKILL.md")
        write(p, "---\nname: demo\ndescription: Fixes bugs: finds the cause. Use when a test fails and nobody knows why.\n---\n# b\n")
        rc, text = run("lint", os.path.dirname(p), "--project", self.proj)
        self.assertEqual(rc, 1)
        self.assertIn("ST027", text)
        self.assertIn("description: a colon and a space in unquoted text", text)

    def test_apply_writes_a_header_that_strict_yaml_reads(self):
        p = skill(self.user, "painter", PAINT)
        new = os.path.join(self.tmp, "new.txt")
        want = PAINT + " It's for games: sprites, \"icons\" and textures."
        write(new, want)
        rc, _ = run("apply", "painter", "--new", new, "--project", self.proj, "--force")
        self.assertEqual(rc, 0)
        self.assertEqual(tidy.header_faults(open(p, encoding="utf-8").read()), [])
        self.assertEqual(tidy.parse_skill(p)["desc"], want)

    def test_similar_without_boundary(self):
        skill(self.user, "feed-scan", FEED)
        skill(self.user, "radar-sweep", FEED + " Daily.")
        skill(self.user, "painter", PAINT)
        rc, text = run("lint", "--project", self.proj)
        self.assertIn("ST019", text)
        self.assertIn("feed-scan", text)
        skill(self.user, "radar-sweep", FEED + " Daily. To collect articles, use feed-scan.")
        skill(self.user, "feed-scan", FEED + " To sweep daily, use radar-sweep.")
        rc, text = run("lint", "--project", self.proj)
        self.assertNotIn("ST019", text)


class TestOwnSkills(unittest.TestCase):
    """This plugin's own skills load in every agent (R-20261222-4)."""

    def test_headers_lengths_and_no_nested_skill(self):
        root = os.path.join(os.path.dirname(HERE), "skills")
        found = sorted(os.path.relpath(os.path.join(d, n), root).replace(os.sep, "/") for d, _, names in os.walk(root) for n in names if n.lower() == "skill.md")
        self.assertEqual(found, ["%s/SKILL.md" % n for n in ("tokenwright-catalog", "tokenwright-skills", "tokenwright")])  # a nested one is a skill of its own in some agents
        for rel in found:
            with self.subTest(rel), open(os.path.join(root, rel), encoding="utf-8") as fh:
                self.assertEqual(tidy.header_faults(fh.read()), [])
                self.assertLessEqual(len(tidy.parse_skill(os.path.join(root, rel))["desc"]), 1024)


class TestConflictsAndRewrite(Base):
    def test_conflicts_report_shared_words_triggers_and_boundaries(self):
        skill(self.user, "feed-scan", FEED)
        skill(self.user, "radar-sweep", FEED + " Daily.")
        skill(self.user, "painter", PAINT)
        rc, text = run("conflicts", "--project", self.proj, "--json")
        ps = json.loads(text)
        self.assertEqual(len(ps), 1)
        self.assertEqual((ps[0]["a"], ps[0]["b"]), ("feed-scan", "radar-sweep"))
        self.assertIn("scan the feeds", ps[0]["shared_triggers"])
        outs = set()
        for seed in ("1", "2", "3"):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            r = subprocess.run([sys.executable, tidy.__file__, "conflicts", "--project", self.proj, "--json"],
                               env=env, capture_output=True, text=True, encoding="utf-8")
            outs.add(json.dumps(json.loads(r.stdout)[0]["shared_terms"]))
        self.assertEqual(len(outs), 1)
        self.assertTrue(ps[0]["suggest_a"].startswith("To collect articles from news feeds"))
        self.assertTrue(ps[0]["suggest_a"].endswith("use radar-sweep."))

    def test_conflicts_mark_newer_side_and_cross_plugin_name_heads(self):
        # harvestwright: 2611.00544 https://arxiv.org/abs/2611.00544 tier A 2026-12-16
        old = skill(self.user, "feed-scan", FEED)
        new = skill(self.user, "radar-sweep", FEED + " Daily.")
        os.utime(old, (1_600_000_000, 1_600_000_000))
        os.utime(new, (1_700_000_000, 1_700_000_000))
        tidy._BORN.clear()
        rc, text = run("conflicts", "--project", self.proj, "--json", "--heads")
        r = json.loads(text)
        self.assertEqual(r["pairs"][0]["newer"], "radar-sweep")
        self.assertEqual(r["pairs"][0]["newer_by"], "mtime")
        rc, text = run("conflicts", "--project", self.proj)
        self.assertIn("newer: radar-sweep (by mtime)", text)
        # mixed sources (git date vs file time) are not compared
        real = tidy.skill_born
        tidy.skill_born = lambda path: (1_800_000_000, "git") if "radar" in path else (1_600_000_000, "mtime")
        try:
            r = json.loads(run("conflicts", "--project", self.proj, "--json", "--heads")[1])
        finally:
            tidy.skill_born = real
        self.assertIsNone(r["pairs"][0]["newer"])
        self.assertIn(r["pairs"][0]["newer_by"], ("git/mtime", "mtime/git"))
        sk = [{"id": "a:paper-writer", "name": "paper-writer", "plugin": "a"},
              {"id": "b:paper-reader", "name": "paper-reader", "plugin": "b"},
              {"id": "c:tidy-x", "name": "tidy-x", "plugin": "c"},
              {"id": "c:tidy-y", "name": "tidy-y", "plugin": "c"}]
        self.assertEqual(tidy.name_head_notes(sk), [{"head": "paper", "skills": ["a:paper-writer", "b:paper-reader"]}])

    def test_check_flags_lost_triggers_and_apply_writes_with_backup(self):
        p = skill(self.user, "feed-scan", FEED)
        skill(self.user, "radar-sweep", FEED + " Daily.")
        write(p, open(p, encoding="utf-8").read(), crlf=True)
        bad = "Summarises news articles about storage. Use when asked for news."
        rc, text = run("check", p, "--desc", bad, "--project", self.proj, "--json")
        r = json.loads(text)
        self.assertFalse(r["ok"])
        self.assertIn("scan the feeds", [x["trigger"] for x in r["lost_triggers"]])
        rc, _ = run("apply", p, "--desc", bad, "--project", self.proj)
        self.assertEqual(rc, 1)
        good = ("Collect articles from news feeds about databases and storage engines into tagged notes and trend lines. "
                "Use when the user says 'scan the feeds' or 'what is new in databases'. To sweep daily, use radar-sweep.")
        rc, text = run("check", p, "--desc", good, "--project", self.proj, "--json")
        r = json.loads(text)
        self.assertTrue(r["ok"], r)
        rc, text = run("apply", p, "--desc", good, "--project", self.proj)
        self.assertEqual(rc, 0, text)
        raw = open(p, "rb").read()
        self.assertIn(b"\r\n", raw)
        self.assertNotIn(b"\n\n\r", raw)
        self.assertEqual(tidy.parse_skill(p)["desc"], good)
        self.assertIn("name: feed-scan", raw.decode("utf-8"))
        backups = [f for _, _, fs in os.walk(os.path.join(self.tmp, "state", "backups")) for f in fs]
        self.assertEqual(backups, ["feed-scan.SKILL.md"])

    def test_apply_refuses_installed_plugin_copy(self):
        cache = os.path.join(self.home, ".claude", "plugins", "cache", "mk", "plug", "1.0")
        p = skill(os.path.join(cache, "skills"), "plug-skill", PAINT)
        write(os.path.join(self.home, ".claude", "plugins", "installed_plugins.json"),
              json.dumps({"version": 2, "plugins": {"plug@mk": [{"scope": "user", "installPath": cache}]}}))
        rc, text = run("apply", "plug:plug-skill", "--desc", PAINT + " Now shorter.", "--project", self.proj)
        self.assertEqual(rc, 1)
        self.assertIn("installed plugin copy", text)

    def test_block_scalar_description_is_replaced_whole(self):
        p = os.path.join(self.user, "blocky", "SKILL.md")
        write(p, "---\nname: blocky\ndescription: >-\n  Old text\n  more old.\nlicense: MIT\n---\nbody\n")
        tidy.set_description(p, "New text. Use when asked.")
        t = open(p, encoding="utf-8").read()
        self.assertIn('description: "New text. Use when asked."\nlicense: MIT\n', t)
        self.assertNotIn("Old text", t)

    def test_backup_beside_file_when_state_dir_is_not_writable(self):
        p = os.path.join(self.user, "rohome", "SKILL.md")
        write(p, "---\nname: rohome\ndescription: Old text.\n---\nbody\n")
        blocker = os.path.join(self.home, "not-a-dir")
        write(blocker, "x")
        old = os.environ.get("SKILLTIDY_STATE")
        os.environ["SKILLTIDY_STATE"] = os.path.join(blocker, "state")
        try:
            b = tidy.set_description(p, "New text. Use when asked.")
        finally:
            if old is None:
                os.environ.pop("SKILLTIDY_STATE")
            else:
                os.environ["SKILLTIDY_STATE"] = old
        self.assertTrue(b.startswith(p + ".bak-"))
        self.assertIn("Old text", open(b, encoding="utf-8").read())
        self.assertIn("New text", open(p, encoding="utf-8").read())


class TestUsageBudgetOffload(Base):
    def transcript(self):
        d = os.path.join(self.home, ".claude", "projects", "p1")
        rows = [
            {"type": "user", "message": {"role": "user", "content": "please scan the feeds for me"}},
            {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "feed-scan"}}]}},
            {"type": "user", "message": {"role": "user", "content": "<command-name>/painter</command-name>"}},
            {"type": "user", "message": {"role": "user", "content": "what is new in databases this week"}},
            {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "ok"}]}},
        ]
        write(os.path.join(d, "s1.jsonl"), "\n".join(json.dumps(r) for r in rows) + "\n")

    def test_usage_offload_write_and_budget(self):
        skill(self.user, "feed-scan", FEED)
        skill(self.user, "painter", PAINT)
        skill(self.user, "idle-one", "Converts old ledger exports into CSV files for audits. Use when the user mentions a ledger export.")
        self.transcript()
        self.assertEqual(tidy.usage(30), {"feed-scan": 1, "painter": 1})
        write(os.path.join(self.home, ".claude", "settings.json"), json.dumps({"theme": "dark"}))
        rc, text = run("offload", "--project", self.proj, "--json")
        r = json.loads(text)
        self.assertEqual(r["skillOverrides"], {"idle-one": "name-only"})
        rc, text = run("offload", "--project", self.proj, "--write")
        st = json.load(open(os.path.join(self.home, ".claude", "settings.json")))
        self.assertEqual(st, {"theme": "dark", "skillOverrides": {"idle-one": "name-only"}})
        self.assertEqual(tidy.scan("claude", self.proj)[1]["listed_chars"], len("idle-one"))
        b = tidy.budgets(tidy.scan("claude", self.proj), 20000)
        self.assertTrue(b["claude"]["over"])
        self.assertEqual((b["codex"]["budget"], b["codex"]["unit"]), (400, "tokens"))
        skills = tidy.scan("claude", self.proj)
        line = sum(len("- :  (file: )") + len(s["name"]) + len(s["desc"]) + len(s["path"]) for s in tidy.listed(skills))
        self.assertEqual(b["codex"]["used"], tidy.codex_tokens(line))
        self.assertEqual(tidy.est_tokens(2300), 1000)  # measured rate, T-20261116-10
        self.assertEqual(tidy.codex_tokens(4000), 1000)  # Codex counts bytes / 4
        fallback = tidy.budgets(skills, 0)["codex"]
        self.assertEqual((fallback["budget"], fallback["unit"], fallback["used"]), (8000, "chars", line))

    def test_claude_budget_honours_char_budget_override(self):
        os.environ.pop("SLASH_COMMAND_TOOL_CHAR_BUDGET", None)
        settings = os.path.join(self.home, ".claude", "settings.json")
        write(settings, json.dumps({"env": {}}))
        self.assertEqual(tidy.claude_char_budget(1000000), (10000, "1% of the window"))
        write(settings, json.dumps({"env": {"SLASH_COMMAND_TOOL_CHAR_BUDGET": "80000"}}))
        self.assertEqual(tidy.claude_char_budget(1000000), (80000, "SLASH_COMMAND_TOOL_CHAR_BUDGET"))
        os.environ["SLASH_COMMAND_TOOL_CHAR_BUDGET"] = "12345"
        try:
            self.assertEqual(tidy.claude_char_budget(1000000)[0], 12345)
            os.environ["SLASH_COMMAND_TOOL_CHAR_BUDGET"] = "nope"
            self.assertEqual(tidy.claude_char_budget(1000000)[0], 10000)
        finally:
            os.environ.pop("SLASH_COMMAND_TOOL_CHAR_BUDGET", None)
        write(settings, json.dumps({"env": {"SLASH_COMMAND_TOOL_CHAR_BUDGET": "-5"}}))
        self.assertEqual(tidy.budgets([], 1000000)["claude"]["budget_chars"], 10000)

    def test_headless_sessions_are_not_uses(self):
        d = os.path.join(self.home, ".claude", "projects", "p2")
        call = {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "name": "Skill", "input": {"skill": "feed-scan"}}]}}
        sdk = [{"type": "user", "entrypoint": "sdk-cli", "message": {"content": "x"}}, call]
        temp = [{"type": "user", "entrypoint": "claude-vscode", "cwd": tempfile.gettempdir(), "message": {"content": "x"}}, call]
        person = [{"type": "user", "entrypoint": "claude-vscode", "cwd": os.path.abspath(os.sep + "work-not-temp"),
                   "message": {"content": "x"}}, call]
        for name, rows in (("a.jsonl", sdk), ("b.jsonl", temp), ("c.jsonl", person)):
            write(os.path.join(d, name), "\n".join(json.dumps(r) for r in rows) + "\n")
        self.assertEqual(tidy.usage(30), {"feed-scan": 1})
        self.assertEqual(tidy.usage(30, headless=True), {"feed-scan": 2})

    def test_harvest_brief(self):
        skill(self.user, "feed-scan", FEED)
        skill(self.user, "radar-sweep", FEED + " Daily.")
        self.transcript()
        rc, text = run("harvest", "feed-scan", "--project", self.proj)
        self.assertEqual(rc, 0)
        brief = open(os.path.join(self.tmp, "state", "briefs", "feed-scan.md"), encoding="utf-8").read()
        self.assertIn("One-rewrite brief", brief)
        self.assertIn("what is new in databases this week", brief)  # matched a trigger, skill not invoked
        self.assertIn("radar-sweep", brief)


class TestSentListing(Base):
    """budget and offload read the listing Claude Code recorded: bundled and MCP server skills are not on disk."""

    def setUp(self):
        super().setUp()
        self.work = os.path.abspath(os.sep + "work-not-temp")  # a folder under temp would count as a headless run
        skill(self.user, "feed-scan", FEED)
        write(os.path.join(self.user, "graph", "SKILL.md"), "---\nname: graph-windows\ndescription: %s\n---\nbody\n" % PAINT)

    def listing(self, name, own, served=(), cwd=None, entry="cli", age=0, folder="p", initial=True, extra=()):
        """A transcript with one listing: own and served are {name: description or None}."""
        line = lambda n, d: "- " + n + (": " + d if d is not None else "")
        names = lambda skills: [n.split(" (")[0] for n in skills]
        text = "\n".join(line(n, d) for n, d in own.items())
        a = {"type": "skill_listing", "isInitial": initial, "content": text, "names": names(own)}
        if served:
            a.update(contentWithoutServedSkills=text, names=names(own) + names(served),
                     content=text + "\n\nFrom MCP servers:\n" + "\n".join(line(n, d) for n, d in served.items()))
        row = {"type": "attachment", "entrypoint": entry, "cwd": cwd or self.work, "timestamp": "2026-12-22T10:00:00Z", "version": "2.1.354", "attachment": a}
        p = os.path.join(self.home, ".claude", "projects", folder, name + ".jsonl")
        write(p, "\n".join(json.dumps(r) for r in [row] + list(extra)) + "\n")
        os.utime(p, (os.path.getmtime(p) - age,) * 2)

    def sent(self, project=None):
        rc, text = run("budget", "--project", project or self.work, "--json")
        self.assertEqual(rc, 0)
        return json.loads(text)["sent"]

    def test_bundled_and_served_skills_are_told_apart_from_those_on_disk(self):
        own = {"feed-scan": FEED, "graph (graph-windows)": PAINT, "duo:one": "x", "tall": "Line one.\nTRIGGER when a\n- b: c", "small": "Short."}
        self.listing("s1", own, {"tasks:plan": "Plan a day."})
        s = self.sent()
        self.assertEqual((s["skills"], s["version"], s["date"], s["same_folder"]), (6, "2.1.354", "2026-12-22", True))
        self.assertEqual(s["bundled"], {"tall": len("- tall: Line one.\nTRIGGER when a\n- b: c") + 1, "small": len("- small: Short.") + 1})
        self.assertEqual(list(s["bundled"]), ["tall", "small"])  # largest first
        self.assertEqual((s["served"], s["served_chars"]), (["tasks:plan"], len("\n\nFrom MCP servers:\n- tasks:plan: Plan a day.")))
        self.assertEqual(s["name_only"], [])
        text = run("budget", "--project", self.work)[1]
        self.assertIn("6 skills", text)
        self.assertIn("2 come with Claude Code", text)
        self.assertIn("1 come from MCP servers", text)
        self.assertNotIn("name only", text)

    def test_the_newest_session_of_this_folder_that_a_person_ran_is_used(self):
        self.listing("old", {"old-one": "x"}, age=500)
        self.listing("mine", {"mine": "x"}, age=400)
        self.listing("far", {"far": "x"}, cwd=os.path.abspath(os.sep + "work-not-temp-2"), age=300)
        self.listing("eval", {"eval": "x"}, entry="sdk-cli", age=200)
        self.listing("sub", {"sub": "x"}, age=100, folder=os.path.join("p", "mine", "subagents"))
        self.assertEqual(list(self.sent()["bundled"]), ["mine"])
        self.assertEqual(list(self.sent(self.work + "-2")["bundled"]), ["far"])
        self.assertIsNone(self.sent(self.work + "-3"))  # a longer name is another folder
        inner = self.sent(os.path.join(self.work, "part"))
        self.assertEqual((list(inner["bundled"]), inner["same_folder"]), (["mine"], False))
        self.assertIn("started in " + self.work, run("budget", "--project", os.path.join(self.work, "part"))[1])

    def test_the_folder_is_the_one_the_session_started_in(self):
        """A session moves to other folders; its project skills stay those of the folder it was started in."""
        start = os.path.join(self.tmp, "start")
        skill(os.path.join(start, ".claude", "skills"), "house-rules", FEED)
        moved = os.path.abspath(os.sep + "moved-to")
        attachment = {"type": "skill_listing", "isInitial": True, "content": "- house-rules: x\n- tall: y", "names": ["house-rules", "tall"]}
        rows = [{"type": "summary"}, {"type": "user", "entrypoint": "cli", "cwd": start}, {"type": "attachment", "cwd": moved, "version": "2.1.354", "attachment": attachment}]
        write(os.path.join(self.home, ".claude", "projects", "p", "s1.jsonl"), "\n".join(json.dumps(r) for r in rows) + "\n")
        with mock.patch.object(tidy, "headless_session", return_value=False):  # the start folder is under temp here
            s = tidy.sent_listing(start)
            self.assertEqual((s["folder"], s["same_folder"], list(s["bundled"])), (start, True, ["tall"]))
            self.assertIsNone(tidy.sent_listing(moved))

    def test_the_last_full_listing_of_a_session_counts(self):
        row = lambda n, initial: {"type": "attachment", "cwd": self.work, "attachment": {"type": "skill_listing", "isInitial": initial, "content": "- %s: x" % n, "names": [n]}}
        self.listing("s1", {"first": "x"}, extra=[row("second", True), row("change-only", False), {"type": "attachment", "cwd": self.work, "attachment": {"type": "skill_listing", "isInitial": True}}])
        self.assertEqual(list(self.sent()["bundled"]), ["second"])

    def test_skills_listed_by_name_only_are_named(self):
        self.listing("s1", {"feed-scan": None, "big": "A description."})
        self.assertEqual(self.sent()["name_only"], ["feed-scan"])
        self.assertIn("1 are listed by name only (over the budget, or set so): feed-scan", run("budget", "--project", self.work)[1])

    def test_offload_offers_unused_bundled_skills_and_never_writes_them(self):
        call = {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "name": "Skill", "input": {"skill": "used"}}]}}
        self.listing("s1", {"feed-scan": FEED, "used": "In use.", "idle": "Never called.", "quiet": None}, extra=[call])
        text = run("offload", "--project", self.work)[1]
        self.assertIn('{"skillOverrides": {"idle": "name-only"}}', text)
        run("offload", "--project", self.work, "--write")
        st = json.load(open(os.path.join(self.home, ".claude", "settings.json"), encoding="utf-8"))
        self.assertEqual(st["skillOverrides"], {"feed-scan": "name-only", "graph-windows": "name-only"})

    def test_no_recorded_session_says_nothing(self):
        self.assertIsNone(self.sent())
        self.assertNotIn("newest session", run("budget", "--project", self.work)[1])
        self.assertNotIn("come with Claude Code", run("offload", "--project", self.work)[1])


class TestConfigDir(Base):
    def test_claude_config_dir_moves_every_claude_path(self):
        cfg = os.path.join(self.tmp, "altcfg")
        os.environ["CLAUDE_CONFIG_DIR"] = cfg
        try:
            skill(os.path.join(cfg, "skills"), "painter", PAINT)
            skill(self.user, "ignored", FEED)  # ~/.claude is not read when the variable is set
            write(os.path.join(cfg, "settings.json"), json.dumps({"skillOverrides": {"painter": "name-only"}}))
            sk = tidy.scan("claude", self.proj)
            self.assertEqual([s["id"] for s in sk], ["painter"])
            self.assertEqual(sk[0]["listed_chars"], len("painter"))
            write(os.path.join(cfg, ".claude.json"), json.dumps({"mcpServers": {"x": {"alwaysLoad": True}}}))
            self.assertEqual(tidy.mcp_settings(self.proj)["always_load"], ["x"])
        finally:
            del os.environ["CLAUDE_CONFIG_DIR"]


class TestStartup(Base):
    def test_chain_follows_imports_and_ancestors(self):
        write(os.path.join(self.home, ".claude", "CLAUDE.md"), "user rules\n")
        write(os.path.join(self.tmp, "CLAUDE.md"), "parent rules\n")
        write(os.path.join(self.proj, "CLAUDE.md"), "@AGENTS.md\nclaude notes\n")
        write(os.path.join(self.proj, "AGENTS.md"), "x" * 4000)
        tmp = os.path.normcase(self.tmp)  # the ancestor walk also reaches real folders above the temp dir
        paths = [os.path.basename(x["path"]) + ":" + str(x["via"]) for x in tidy.instruction_chain(self.proj)
                 if os.path.normcase(x["path"]).startswith(tmp)]
        self.assertIn("AGENTS.md:CLAUDE.md", paths)
        self.assertEqual(sum(1 for p in paths if p.startswith("CLAUDE.md")), 3)
        write(os.path.join(self.home, ".claude.json"), json.dumps({"mcpServers": {"a": {"alwaysLoad": True}, "b": {}}}))
        write(os.path.join(self.home, ".claude", "settings.json"), json.dumps({"env": {"ENABLE_TOOL_SEARCH": "false"}}))
        rc, text = run("startup", "--project", self.proj)
        self.assertIn("alwaysLoad (schemas loaded upfront): a", text)
        self.assertIn("tool search is off", text)

    def test_startup_reasons_counts_rules_with_reasons(self):
        rules = ("# Rules\n\n"
                 "- Run the tests before every commit.\n"
                 "- Since 2026-10-11: merge your own PR once checks pass.\n"
                 "- Never edit the index by hand because the build overwrites it.\n"
                 "- Keep each SKILL.md under 150 lines (L-0042).\n"
                 "- Use plain short sentences in every doc.\n\n"
                 "Always write the log entry before you finish.\n"
                 "```\n- never parsed inside a fence\n```\n")
        write(os.path.join(self.proj, "CLAUDE.md"), rules)
        got = tidy.rule_lines(rules)
        self.assertEqual(len(got), 6)
        self.assertEqual([r["line"] for r in got if r["reason"]], [4, 5, 6])
        rc, text = run("startup", "--project", self.proj, "--reasons", "--json")
        mine = [r for r in json.loads(text)["reasons"] if os.path.normcase(r["path"]) == os.path.normcase(os.path.join(self.proj, "CLAUDE.md"))]
        self.assertEqual((mine[0]["rules"], mine[0]["with_reason"]), (6, 3))
        self.assertEqual([r["line"] for r in mine[0]["reasonless"]], [3, 7, 9])

    def test_reasons_join_continuations_and_skip_tilde_fences(self):
        got = tidy.rule_lines("- Always run the tests before you commit.\n  why: CI is slow.\n")
        self.assertEqual((len(got), got[0]["reason"]), (1, True))  # reason on the continuation line counts
        wrapped = tidy.rule_lines("- Keep every script on the standard library\nand never add a dependency to it.\n- Use short plain sentences in docs.\n")
        self.assertEqual([r["line"] for r in wrapped], [1, 3])  # a wrapped line is no rule of its own
        fenced = tidy.rule_lines("~~~\n- never parsed inside a tilde fence\n~~~\n- Run the tests before every commit.\n")
        self.assertEqual([r["line"] for r in fenced], [4])



class TestGaps(Base):
    def test_apostrophes_similarity_rule_and_repo_root_lint(self):
        self.assertEqual(tidy.triggers("the interview app's questions (\"give him Pin Down\") and 'refresh x'"), ["give him Pin Down", "refresh x"])
        skill(self.user, "feed-scan", FEED)
        p = skill(self.user, "radar-sweep", "Sweeps radar data from weather stations into daily maps. Use when the user asks for a radar sweep.")
        rc, text = run("check", p, "--desc", FEED + " Radar too.", "--project", self.proj, "--json")
        r = json.loads(text)
        self.assertFalse(r["similarity_ok"])
        self.assertFalse(r["ok"])
        repo = os.path.join(self.tmp, "repo")
        skill(os.path.join(repo, "skills"), "painter", PAINT)
        rc, text = run("lint", repo, "--project", self.proj, "--min", "info")
        self.assertNotIn("ST004", text)
        self.assertIn("1 skills checked", text)
        rules = TestLint.rules
        self.assertNotIn("ST011", rules(self, "Sets repos up. Use at the start of a project or on 'stop relearning things'."))
        self.assertNotIn("ST009", rules(self, "Sets repos up for agents with docs. Use at the start of a new project."))


class TestBody(Base):
    BODY = ("# Demo\n\nIntro line.\n\n## Step 1: do the thing\n\nRun the script.\n\n"
            "## Examples\n\n" + "".join("Example %d: input, output and a short explanation of the case.\n" % i for i in range(60)) +
            "\n### Edge cases\n\nSome edge notes.\n\n```\n## not a heading inside a fence\n```\n\n"
            "## Report\n\nSay what changed.\n")

    def test_sections_finds_supplementary_and_ignores_fenced_headings(self):
        p = skill(self.user, "demo", PAINT, body=self.BODY)
        _, body = tidy.body_of(p)
        heads = [s["heading"] for s in tidy.sections(body)]
        self.assertEqual(heads, ["Step 1: do the thing", "Examples", "Edge cases", "Report"])
        cands = [c["heading"] for c in tidy.offload_candidates(p)]
        self.assertEqual(cands, ["Examples"])
        rc, text = run("sections", "demo", "--project", self.proj)
        self.assertIn("-> move to references/examples.md", text)

    def test_split_moves_section_leaves_pointer_and_keeps_crlf(self):
        p = skill(self.user, "demo", PAINT, body=self.BODY)
        write(p, open(p, encoding="utf-8").read(), crlf=True)
        rc, text = run("split", "demo", "--section", "Examples", "--when", "short", "--project", self.proj)
        self.assertEqual(rc, 1)  # --when too vague
        rc, text = run("split", "demo", "--section", "Examples", "--when", "the user asks for worked examples or edge cases", "--project", self.proj)
        self.assertEqual(rc, 0, text)
        raw = open(p, "rb").read().decode("utf-8")
        self.assertIn("\r\n", raw)
        self.assertIn("## Examples\r\n\r\nRead [references/examples.md](references/examples.md) when the user asks for worked examples or edge cases.", raw)
        self.assertNotIn("Example 5:", raw)
        self.assertIn("## Report", raw)
        self.assertIn("## not a heading inside a fence", open(os.path.join(self.user, "demo", "references", "examples.md"), encoding="utf-8").read())
        ref = open(os.path.join(self.user, "demo", "references", "examples.md"), encoding="utf-8").read()
        self.assertTrue(ref.startswith("# Examples\n"))
        self.assertIn("\n## Edge cases\n", ref)  # ### moved up one level
        self.assertEqual(tidy.parse_skill(p)["desc"], PAINT)
        rc, text = run("split", "demo", "--section", "Nope", "--when", "never happens in practice", "--project", self.proj)
        self.assertEqual(rc, 1)
        rc, text = run("split", "demo", "--section", "Report", "--to", "../escape.md", "--when", "the final report is written", "--project", self.proj)
        self.assertEqual(rc, 1)

    def test_long_reference_gets_contents_and_lint_rules(self):
        big = "# Demo\n\n## Step 1\n\nGo.\n\n## Reference tables\n\n" + "".join("### Topic %d\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n" % i for i in range(20))
        p = skill(self.user, "demo", PAINT, body=big)
        rc, _ = run("split", "demo", "--section", "Reference tables", "--when", "a task needs the lookup tables", "--project", self.proj)
        ref = open(os.path.join(self.user, "demo", "references", "reference-tables.md"), encoding="utf-8").read()
        self.assertIn("## Contents", ref)
        d = os.path.join(self.user, "demo", "references")
        write(os.path.join(d, "a.md"), "# A\n\nSee [b](b.md) and [research](../RESEARCH.md).\n")
        write(os.path.join(d, "b.md"), "# B\n")
        write(os.path.join(self.user, "demo", "RESEARCH.md"), "# R\n")
        write(p, open(p, encoding="utf-8").read() + "\nRun scripts\\tool.py.\n")
        s = tidy.parse_skill(p)
        s.update({"id": "demo", "plugin": None})
        rules = [r for r, _, _ in tidy.lint_skill(s)]
        self.assertIn("ST021", rules)
        self.assertIn("ST023", rules)
        nested, _ = tidy.reference_problems(os.path.join(self.user, "demo"))
        self.assertEqual(nested, ["references/a.md"])

    def test_missing_bundled_link_and_secret(self):
        body = "# Demo\n\nSee [ref](references/here.md), [gone](references/gone.md), [web](https://x.io/a.md).\n\n```\n[example](nope.md)\n```\n"
        p = skill(self.user, "demo", PAINT, body=body)
        write(os.path.join(self.user, "demo", "references", "here.md"), "# Here\n")
        write(os.path.join(self.user, "demo", "evals", "evals.json"), '{"token": "ghp_' + "a" * 36 + '"}')
        s = tidy.parse_skill(p)
        s.update({"id": "demo", "plugin": None})
        rules = {r: m for r, _, m in tidy.lint_skill(s)}
        self.assertIn("references/gone.md", rules["ST024"])
        self.assertNotIn("nope.md", rules["ST024"])
        self.assertNotIn("ST025", rules)  # test fixtures under evals/ may carry fake tokens
        write(os.path.join(self.user, "demo", "scripts", "call.py"), 'KEY = "sk-ant-' + "b" * 30 + '"\n')
        rules = {r: m for r, _, m in tidy.lint_skill(s)}
        self.assertIn("scripts/call.py", rules["ST025"])


class TestParkedFind(unittest.TestCase):
    def test_bm25_ranks_matching_line_first_and_skips_unrelated(self):
        d = tempfile.mkdtemp()
        idx = os.path.join(d, "PARKED.md")
        with open(idx, "w", encoding="utf-8") as fh:
            fh.write("## Parked skills\n\n### a\n"
                     "- `pixel-make`: Turn renders into pixel art sprite sheets. `x/SKILL.md`\n"
                     "- `trip-plan`: Plan a family trip and packing list. `y/SKILL.md`\n"
                     "- `net-worth`: Track money records and net worth. `z/SKILL.md`\n"
                     "- `scam-check` (unpark): Judge whether a message is a scam. `s/SKILL.md`\n")
        self.assertEqual(tidy.parked_find(idx, "is this a scam")[0][1], "scam-check")
        self.assertEqual(tidy.parked_find(idx, "sprites")[0][1], "pixel-make")
        hits = tidy.parked_find(idx, "make a pixel sprite sheet")
        self.assertEqual(hits[0][1], "pixel-make")
        self.assertEqual(tidy.parked_find(idx, "plan the trip")[0][1], "trip-plan")
        self.assertEqual(tidy.parked_find(idx, "quantum chromodynamics"), [])
        self.assertEqual(len(tidy.parked_find(idx, "plan pixel money", top=2)), 2)

    def test_find_reads_past_the_cut_index_line(self):
        d = tempfile.mkdtemp()
        far = "Make and check maps of places, coasts and rivers " + "in many careful styles " * 8 + "including hex crawls and subway diagrams."
        write(os.path.join(d, "maps", "SKILL.md"), "---\nname: maps\ndescription: \"%s\"\nwhen_to_use: on 'draw a treasure chart'\n---\n# m\n" % far)
        line = tidy.index_line("maps", far)
        self.assertNotIn("subway", line)
        idx = os.path.join(d, "PARKED.md")
        with open(idx, "w", encoding="utf-8") as fh:
            fh.write("- `maps`: %s `%s/SKILL.md`\n" % (line, os.path.join(d, "maps").replace(os.sep, "/"))
                     + "- `gone`: Sketch a diagram of a program. `%s/none/SKILL.md`\n" % d.replace(os.sep, "/"))
        self.assertEqual(tidy.parked_find(idx, "a subway diagram")[0][1], "maps")
        self.assertEqual(tidy.parked_find(idx, "treasure")[0][1], "maps")
        self.assertEqual(tidy.parked_find(idx, "sketch the program")[0][1], "gone")  # no file: its line still counts
        self.assertIn("SKILL.md", tidy.parked_find(idx, "subway")[0][2])  # what is printed stays the short line

    def test_find_tells_c_sharp_from_c_plus_plus(self):
        idx = os.path.join(tempfile.mkdtemp(), "PARKED.md")
        with open(idx, "w", encoding="utf-8") as fh:
            fh.write("- `dotnet`: Events and records in C#. `x`\n- `native`: Templates in C++17 (C++). `x`\n- `disk`: Clean the C: drive, plan C, PR#12. `x`\n")
        for query, want in (("write a C# class", ["dotnet"]), ("c++", ["native"]), ("F#", [])):
            self.assertEqual([h[1] for h in tidy.parked_find(idx, query)], want, query)


class TestParking(Base):
    def cfg(self, name):
        return os.path.join(self.home, ".claude", name)

    def test_park_moves_indexes_into_claude_md_and_unpark_restores(self):
        skill(self.user, "feed-scan", FEED)
        skill(self.user, "painter", PAINT, body="# painter\n\nRun ${CLAUDE_SKILL_DIR}/scripts/go.py\n")
        write(self.cfg("CLAUDE.md"), "# my rules\n\nkeep this\n", crlf=True)
        rc, text = run("park", "feed-scan", "--project", self.proj)
        self.assertEqual(rc, 0, text)
        lot = os.path.join(self.home, ".agents", "parked-skills")
        self.assertTrue(os.path.isfile(os.path.join(lot, "feed-scan", "SKILL.md")))
        self.assertFalse(os.path.exists(os.path.join(self.user, "feed-scan")))
        self.assertNotIn("feed-scan", [s["name"] for s in tidy.scan("claude", self.proj)])
        run("park", "painter", "--project", self.proj)
        raw = open(self.cfg("CLAUDE.md"), "rb").read().decode("utf-8")
        self.assertIn("\r\n", raw)
        self.assertIn("keep this", raw)
        self.assertEqual(raw.count(tidy.MARK_START), 1)
        self.assertIn("- `feed-scan`: Collect articles from news feeds", raw)
        self.assertIn("feed-scan/SKILL.md`", raw)
        self.assertIn("- `painter` (unpark):", raw)
        self.assertIn("read that SKILL.md in full before acting", raw)
        idx = open(os.path.join(lot, "PARKED.md"), encoding="utf-8").read()
        self.assertIn("### feed", idx)
        rc, text = run("parked", "doctor", "--project", self.proj)
        self.assertIn("painter: uses ${CLAUDE_SKILL_DIR}", text)
        rc, text = run("unpark", "feed-scan", "--project", self.proj)
        self.assertEqual(rc, 0, text)
        self.assertTrue(os.path.isfile(os.path.join(self.user, "feed-scan", "SKILL.md")))
        raw = open(self.cfg("CLAUDE.md"), "rb").read().decode("utf-8")
        self.assertNotIn("`feed-scan`", raw)
        run("unpark", "painter", "--project", self.proj)
        raw = open(self.cfg("CLAUDE.md"), "rb").read().decode("utf-8")
        self.assertNotIn(tidy.MARK_START, raw)  # empty lot: block removed
        self.assertTrue(raw.startswith("# my rules"))

    def test_plain_folder_under_a_linked_parent_is_not_a_link(self):
        real = os.path.join(self.tmp, "real-parent")
        os.makedirs(os.path.join(real, "child"))
        tidy.make_link(real, os.path.join(self.tmp, "linked-parent"))  # like /var on macOS or 8.3 names on Windows
        self.assertFalse(tidy.is_link(os.path.join(self.tmp, "linked-parent", "child")))
        self.assertTrue(tidy.is_link(os.path.join(self.tmp, "linked-parent")))

    def test_link_is_removed_not_its_target_and_comes_back(self):
        src = os.path.join(self.tmp, "repo", "skills", "feed-scan")
        skill(os.path.dirname(src), "feed-scan", FEED)
        os.makedirs(self.user, exist_ok=True)
        tidy.make_link(src, os.path.join(self.user, "feed-scan"))
        self.assertTrue(tidy.is_link(os.path.join(self.user, "feed-scan")))
        rc, text = run("park", "feed-scan", "--project", self.proj)
        self.assertIn("(link)", text)
        self.assertFalse(os.path.exists(os.path.join(self.user, "feed-scan")))
        self.assertTrue(os.path.isfile(os.path.join(src, "SKILL.md")))  # the target is untouched
        run("unpark", "feed-scan", "--project", self.proj)
        self.assertTrue(tidy.is_link(os.path.join(self.user, "feed-scan")))

    def test_a_damaged_settings_or_manifest_is_refused_not_replaced(self):
        # harvestwright: mini-agent https://github.com/MiniMax-AI/Mini-Agent tier - 2026-12-22 (its note tool reads a
        # damaged file as empty, then saves over it; `unpark` did the same to settings.json)
        skill(self.user, "painter", PAINT)
        skill(self.user, "walker", FEED)
        cache = os.path.join(self.cfg("plugins"), "cache", "mk", "plug", "1.0")
        skill(os.path.join(cache, "skills"), "plug-one", FEED)
        write(os.path.join(self.cfg("plugins"), "installed_plugins.json"),
              json.dumps({"version": 2, "plugins": {"plug@mk": [{"scope": "user", "installPath": cache}]}}))
        settings, manifest = self.cfg("settings.json"), tidy.manifest_path("user")
        write(settings, json.dumps({"permissions": {"deny": ["Read(.env)"]}}))

        def refused(path, raw, *argv):
            with open(path, "rb") as fh:
                good = fh.read()
            with open(path, "wb") as fh:
                fh.write(raw)
            rc, text = run(*argv, "--project", self.proj)
            with open(path, "rb") as fh:
                self.assertEqual(fh.read(), raw, argv)
            self.assertEqual((rc, text[:8]), (1, "refused:"), (argv, text))
            with open(path, "wb") as fh:
                fh.write(good)

        bad = [b'{"permissions": {"deny": ["Read(.env)"]},}', b'{"a": ', b"\xef\xbb\xbf{}", b"", b"[]"]
        for raw in bad:
            refused(settings, raw, "park", "--plugin", "plug")
            refused(settings, raw, "park", "painter", "--soft")
        self.assertEqual(run("park", "painter", "--soft", "--project", self.proj)[0], 0)
        self.assertEqual(run("park", "--plugin", "plug", "--project", self.proj)[0], 0)
        for raw in bad:
            refused(settings, raw, "unpark", "painter")
            refused(settings, raw, "unpark", "plug:plug-one")
            for argv in (("park", "walker"), ("unpark", "painter"), ("parked", "index"), ("parked", "list")):
                refused(manifest, raw, *argv)
        self.assertTrue(os.path.isfile(os.path.join(self.user, "walker", "SKILL.md")))  # refused before the folder moved
        self.assertEqual(sorted(tidy.load_manifest("user")), ["painter", "plug:plug-one"])
        run("unpark", "painter", "--project", self.proj)
        with open(settings, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["permissions"], {"deny": ["Read(.env)"]})

    def test_soft_plugin_and_project_scope(self):
        skill(self.user, "painter", PAINT)
        rc, _ = run("park", "painter", "--soft", "--project", self.proj)
        self.assertEqual(json.load(open(self.cfg("settings.json")))["skillOverrides"], {"painter": "off"})
        self.assertTrue(os.path.exists(os.path.join(self.user, "painter")))
        run("unpark", "painter", "--project", self.proj)
        self.assertEqual(json.load(open(self.cfg("settings.json")))["skillOverrides"], {})
        cache = os.path.join(self.cfg("plugins"), "cache", "mk", "plug", "1.0")
        skill(os.path.join(cache, "skills"), "plug-one", FEED)
        write(os.path.join(self.cfg("plugins"), "installed_plugins.json"),
              json.dumps({"version": 2, "plugins": {"plug@mk": [{"scope": "user", "installPath": cache}]}}))
        rc, text = run("park", "plug:plug-one", "--project", self.proj)
        self.assertEqual(rc, 1)
        self.assertIn("never moved", text)
        rc, text = run("park", "--plugin", "plug", "--project", self.proj)
        self.assertEqual(rc, 0, text)
        self.assertIs(json.load(open(self.cfg("settings.json")))["enabledPlugins"]["plug@mk"], False)
        self.assertIn("`plug:plug-one`", open(self.cfg("CLAUDE.md"), encoding="utf-8").read())
        cache2 = os.path.join(self.cfg("plugins"), "cache", "mk", "plug", "2.0")
        skill(os.path.join(cache2, "skills"), "plug-one", FEED)
        write(os.path.join(self.cfg("plugins"), "installed_plugins.json"),
              json.dumps({"version": 2, "plugins": {"plug@mk": [{"scope": "user", "installPath": cache2}]}}))
        rc, text = run("parked", "doctor", "--project", self.proj)
        self.assertIn("plug:plug-one: indexed path is an older plugin version", text)
        run("parked", "index", "--project", self.proj)
        self.assertIn(os.path.join("plug", "2.0"), tidy.load_manifest("user", self.proj)["plug:plug-one"]["path"])
        run("unpark", "plug:plug-one", "--project", self.proj)
        self.assertIs(json.load(open(self.cfg("settings.json")))["enabledPlugins"]["plug@mk"], True)
        pskill = skill(os.path.join(self.proj, ".claude", "skills"), "local-one", PAINT + " Local.")
        write(os.path.join(self.proj, "AGENTS.md"), "# agents\n")
        write(os.path.join(self.proj, "CLAUDE.md"), "@AGENTS.md\n")
        rc, text = run("park", "local-one", "--scope", "project", "--project", self.proj)
        self.assertEqual(rc, 0, text)
        self.assertTrue(os.path.isfile(os.path.join(self.proj, ".agents", "parked-skills", "local-one", "SKILL.md")))
        self.assertIn("`local-one`", open(os.path.join(self.proj, "AGENTS.md"), encoding="utf-8").read())
        self.assertNotIn(tidy.MARK_START, open(os.path.join(self.proj, "CLAUDE.md"), encoding="utf-8").read())

    def test_park_removes_alias_links_and_unpark_recreates_them(self):
        skill(self.user, "feed-scan", FEED)
        codex = os.path.join(self.home, ".agents", "skills")
        os.makedirs(codex)
        tidy.make_link(os.path.join(self.user, "feed-scan"), os.path.join(codex, "feed-scan"))
        rc, text = run("park", "feed-scan", "--project", self.proj)
        self.assertEqual(rc, 0, text)
        self.assertFalse(os.path.lexists(os.path.join(codex, "feed-scan")))
        m = tidy.load_manifest("user", self.proj)
        self.assertEqual([tidy._norm_dir(x) for x in m["feed-scan"]["aliases"]], [tidy._norm_dir(os.path.join(codex, "feed-scan"))])
        rc, text = run("parked", "doctor", "--project", self.proj)
        self.assertNotIn("dangling", text)
        rc, text = run("unpark", "feed-scan", "--project", self.proj)
        self.assertEqual(rc, 0, text)
        self.assertTrue(tidy.is_link(os.path.join(codex, "feed-scan")))
        self.assertTrue(os.path.isfile(os.path.join(codex, "feed-scan", "SKILL.md")))

    def test_link_mode_removes_sibling_links_to_the_same_target(self):
        src = os.path.join(self.tmp, "repo", "skills", "feed-scan")
        skill(os.path.dirname(src), "feed-scan", FEED)
        codex = os.path.join(self.home, ".agents", "skills")
        os.makedirs(self.user)
        os.makedirs(codex)
        tidy.make_link(src, os.path.join(self.user, "feed-scan"))
        tidy.make_link(src, os.path.join(codex, "feed-scan"))
        rc, text = run("park", "feed-scan", "--project", self.proj)
        self.assertIn("(link)", text)
        self.assertFalse(os.path.lexists(os.path.join(codex, "feed-scan")))
        self.assertTrue(os.path.isfile(os.path.join(src, "SKILL.md")))
        run("unpark", "feed-scan", "--project", self.proj)
        self.assertTrue(tidy.is_link(os.path.join(codex, "feed-scan")))

    def test_doctor_finds_dangling_links_and_alias_command_records_them(self):
        skill(self.user, "feed-scan", FEED)
        codex = os.path.join(self.home, ".agents", "skills")
        os.makedirs(codex)
        gone = os.path.join(self.tmp, "gone")
        os.makedirs(gone)
        tidy.make_link(gone, os.path.join(codex, "feed-scan"))
        shutil.rmtree(gone)
        rc, text = run("parked", "doctor", "--project", self.proj)
        self.assertIn("dangling link", text)
        self.assertIn("missing folder", text)
        tidy.remove_link(os.path.join(codex, "feed-scan"))
        rc, text = run("park", "feed-scan", "--project", self.proj)
        rc, text = run("parked", "alias", "feed-scan", os.path.join(codex, "feed-scan"), "--project", self.proj)
        self.assertEqual(rc, 0, text)
        run("parked", "alias", "feed-scan", os.path.join(codex, "feed-scan"), "--project", self.proj)
        self.assertEqual(len(tidy.load_manifest("user", self.proj)["feed-scan"]["aliases"]), 1)
        rc, text = run("parked", "alias", "nope", codex, "--project", self.proj)
        self.assertEqual(rc, 1)
        rc, text = run("parked", "doctor", "--project", self.proj)
        self.assertNotIn("dangling", text)
        run("unpark", "feed-scan", "--project", self.proj)
        self.assertTrue(os.path.isfile(os.path.join(codex, "feed-scan", "SKILL.md")))

    def test_index_leaves_out_a_deleted_skill_and_forget_drops_its_entry(self):
        skill(self.user, "feed-scan", FEED)
        skill(self.user, "painter", PAINT)
        run("park", "feed-scan", "--project", self.proj)
        run("park", "painter", "--project", self.proj)
        lot = os.path.join(self.home, ".agents", "parked-skills")
        rc, text = run("parked", "forget", "painter", "--project", self.proj)
        self.assertEqual(rc, 1, text)  # still there: never drop an entry that unpark could restore
        self.assertIn("painter", tidy.load_manifest("user", self.proj))
        shutil.rmtree(os.path.join(lot, "painter"))
        rc, text = run("parked", "index", "--project", self.proj)
        self.assertEqual(rc, 0, text)
        for p in (os.path.join(lot, "PARKED.md"), self.cfg("CLAUDE.md")):
            txt = open(p, encoding="utf-8").read()
            self.assertNotIn("`painter`", txt)
            self.assertIn("`feed-scan`", txt)
        self.assertIn("painter", tidy.load_manifest("user", self.proj))  # a drive may only be away
        rc, text = run("parked", "doctor", "--project", self.proj)
        self.assertIn("parked forget painter", text)
        rc, text = run("parked", "forget", "painter", "--project", self.proj)
        self.assertEqual(rc, 0, text)
        self.assertEqual(sorted(tidy.load_manifest("user", self.proj)), ["feed-scan"])
        rc, text = run("parked", "forget", "painter", "--project", self.proj)
        self.assertEqual(rc, 1, text)

    def test_large_lot_writes_group_summary_and_flags_big_groups(self):
        m = {}
        for i in range(45):
            m["tool-%02d" % i] = {"name": "tool-%02d" % i, "group": "tool", "line": "Use when tool %d" % i, "path": "/x/tool-%02d" % i, "features": []}
        full, block, big = tidy.render_index(m, "python tidy.py")
        self.assertIn("`tool-44`", full)
        self.assertNotIn("`tool-44`", block)
        self.assertIn("### tool (45):", block)
        self.assertEqual(big, ["tool"])
        self.assertEqual(tidy.index_line("x", "Builds charts from data (bar, line, pie) for reports. Use when the user asks ('bar chart of x')."),
                         "Builds charts from data for reports")

class StabilityTest(unittest.TestCase):
    def test_stability_seed_reproduces_reader(self):
        seed = os.path.join(SCRIPTS, "..", "references", "stability-seed.json")
        data = tidy.read_json(seed)
        t = tidy.stability(data["skills"], data["pairs"])["summary"]
        self.assertEqual((t["pairs"], t["skills"]), (13, 36))
        self.assertEqual((t["correct_orig"], t["correct_para"], t["stable"], t["tie"]), (11, 4, 4, 7))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = tidy.main(["conflicts", "--stability", seed])
        self.assertEqual(rc, 0)
        self.assertIn("correct original 11/13; correct paraphrase 4/13", buf.getvalue())


    def _run(self, obj=None, raw=None):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        p = os.path.join(d, "pairs.json")
        write(p, raw if raw is not None else json.dumps(obj))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = tidy.main(["conflicts", "--stability", p])
        return rc, buf.getvalue()

    def test_zero_overlap_is_no_route_not_a_win(self):
        t = tidy.stability({"alpha": "build charts", "zeta": "write prose"},
                           [{"skill": "zeta", "original": "qqq", "paraphrase": "xyz"}])
        r = t["rows"][0]
        self.assertEqual((r["status"], r["stable"], r["correct_orig"], r["correct_para"]), ("NO-ROUTE", False, False, False))

    def test_tie_at_top_is_not_correct_or_stable(self):
        t = tidy.stability({"alpha": "build charts", "zeta": "build charts"},
                           [{"skill": "zeta", "original": "build charts", "paraphrase": "build charts"}])
        r = t["rows"][0]
        self.assertEqual((r["status"], r["stable"], r["correct_orig"]), ("TIE", False, False))
        self.assertEqual(t["summary"]["tie"], 1)

    def test_unknown_skill_is_skipped_with_warning(self):
        rc, out = self._run({"skills": {"alpha": "build charts"},
                             "pairs": [{"skill": "ghost", "original": "a", "paraphrase": "b"}]})
        self.assertEqual(rc, 0)
        self.assertIn("warning: skipped pair for ghost", out)
        self.assertIn("0 pairs", out)

    def test_missing_field_names_the_pair(self):
        rc, out = self._run({"skills": {"alpha": "x"}, "pairs": [{"skill": "alpha", "original": "a"}]})
        self.assertEqual(rc, 2)
        self.assertIn("pair 1", out)
        self.assertIn("paraphrase", out)

    def test_bad_json_reports_parse_error(self):
        rc, out = self._run(raw="{not json")
        self.assertEqual(rc, 2)
        self.assertIn("bad JSON", out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
