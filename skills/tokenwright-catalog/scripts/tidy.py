#!/usr/bin/env python3
# changed: harvestwright: 2608.12610 https://arxiv.org/abs/2608.12610 tier - 2026-12-16 (ST026 bid)
# changed: harvestwright: 2607.09197 https://arxiv.org/abs/2607.09197 tier - 2026-12-17 (conflicts --stability)
# changed: harvestwright: mini-agent https://github.com/MiniMax-AI/Mini-Agent tier - 2026-12-22 (read_json_to_edit)
"""tidy.py (tokenwright-catalog, formerly skill-tidy): keep an agent's skill catalog cheap and unambiguous.

Standard library only (Python 3.8+), Windows, macOS and Linux. Every rule and number cites its evidence in
../references/rules.md and ../RESEARCH.md. Commands:
`parked find` (BM25 ranking of the parked index) was written fresh after harvest fa-omega-mcp-router of
https://github.com/future-agi/omega (Apache-2.0); no code copied.

  python tidy.py scan      [--agent A] [--project P] [--json]         the catalog the agent loads, with cost
  python tidy.py lint      [SKILL_DIR ...] [--agent A] [--json]       rule check of descriptions (all when none given)
  python tidy.py conflicts [--agent A] [--threshold 0.45] [--json]    similar pairs, shared words and triggers, a boundary clause
  python tidy.py conflicts --stability PAIRS.json [--scorer overlap|idf]   does a reworded prompt still route the same
  python tidy.py triggers  SKILL_DIR                                  the trigger phrases and terms a description carries
  python tidy.py check     SKILL_DIR (--new FILE | --desc TEXT)       a proposed description: lint, lost triggers, similarity before/after
  python tidy.py apply     SKILL_DIR (--new FILE | --desc TEXT)       write it into the front matter (backup first; refuses on errors)
  python tidy.py budget    [--agent A] [--window N]                   catalog size against each host's listing budget
  python tidy.py usage     [--days 30] [--json]                       skill invocations from Claude Code and Codex transcripts
  python tidy.py offload   [--days 30] [--write]                      token savings: never-used skills to name-only / off, per host
  python tidy.py startup   [--project P] [--reasons] [--json]               the always-loaded instruction chain, memory and MCP settings
  python tidy.py harvest   NAME [--days 60]                           missed and doubtful invocations, as a one-rewrite brief
  python tidy.py sections  SKILL                                      body sections by size and kind; what could load on demand
  python tidy.py split     SKILL --section H --when TEXT [--to F]     move a section to references/, leave "Read F when TEXT."
  python tidy.py park      NAME [--scope user|project] [--soft] [--plugin P] [--group G]   park out of every scanned root
  python tidy.py unpark    NAME [--scope ...]                         put it back
  python tidy.py parked    [list|index|doctor|suggest|alias N P]  the parking lot and its index in the instruction files
  python tidy.py version

A = claude (default) | codex | copilot | cursor | all.
"""
import argparse
import datetime as _dt
import glob
import itertools
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time

VERSION = "0.4.47"  # tokenwright release, bumped with tw.py
HERE = os.path.dirname(os.path.abspath(__file__))
NL = chr(10)
AGENTS = ["claude", "codex", "copilot", "cursor", "all"]


def home():
    return os.environ.get("SKILLTIDY_HOME") or os.path.expanduser("~")  # tests point this at a temp folder


def claude_dir():
    """Claude Code's config folder: CLAUDE_CONFIG_DIR when set (it moves settings, plugins, projects and
    .claude.json together), otherwise ~/.claude. Found by the eval run, which sets it."""
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(home(), ".claude")


def claude_json():
    return os.path.join(os.environ["CLAUDE_CONFIG_DIR"], ".claude.json") if os.environ.get("CLAUDE_CONFIG_DIR") else os.path.join(home(), ".claude.json")


def state_dir():
    return os.environ.get("SKILLTIDY_STATE") or os.path.join(home(), ".skill-tidy")


def read_text(path, limit=None):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read(limit) if limit else f.read()
    except OSError:
        return ""


def read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def read_json_to_edit(path):
    """The JSON object in a file that is about to be changed and written back; {} when there is no file. A file that
    is there but cannot be read as an object is refused: read as empty, all it holds would be lost in the write."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as ex:
        raise ValueError("%s cannot be read as JSON (%s), so nothing was changed; repair it and run this again" % (path, ex))
    if not isinstance(data, dict):
        raise ValueError("%s does not hold a JSON object, so nothing was changed; repair it and run this again" % path)
    return data


def today():
    return _dt.date.today().isoformat()


CHARS_PER_TOKEN = 2.3  # measured 2026-11-16 (tokenwright T-20261116-10); same rate as tw.py


def est_tokens(chars):
    return int(math.ceil(round(chars / CHARS_PER_TOKEN, 6)))


def codex_tokens(chars):
    """Codex's own skill-listing budget counts bytes / 4; emulate it exactly."""
    return int(math.ceil(chars / 4.0))


def k(n):
    return "%.1fK" % (n / 1000.0) if n >= 1000 else str(n)


# ----------------------------------------------------------------------------- front matter

_BLOCK = ("", ">", ">-", "|", "|-", ">+", "|+")


def _unquote(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] == '"':
        try:
            return json.loads(v)
        except ValueError:
            return v[1:-1]
    if len(v) >= 2 and v[0] == v[-1] == "'":
        return v[1:-1].replace("''", "'")
    return v


def parse_skill(path):
    """Front matter fields (top-level scalars, block scalars, simple lists) plus body stats. Defensive:
    a file with no front matter yields the directory name and an empty description."""
    text = read_text(path)
    lines = text.splitlines()
    fm, body_start = {}, 0
    if lines and lines[0].lstrip("﻿").strip() == "---":
        end = None
        for i in range(1, min(len(lines), 400)):
            if lines[i].strip() == "---":
                end = i
                break
        if end:
            body_start = end + 1
            i = 1
            while i < end:
                ln = lines[i]
                m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", ln)
                if not m:
                    i += 1
                    continue
                key, val = m.group(1), m.group(2).rstrip()
                if val in _BLOCK:
                    more, j = [], i + 1
                    while j < end and (not lines[j].strip() or lines[j][:1].isspace()):
                        more.append(lines[j].strip())
                        j += 1
                    if more and all(x.startswith("- ") or not x for x in more):
                        fm[key] = [_unquote(x[2:]) for x in more if x]
                    elif val.startswith("|"):
                        fm[key] = NL.join(more).strip()
                    else:
                        fm[key] = " ".join(x for x in more if x)
                    i = j
                    continue
                fm[key] = _unquote(val)
                i += 1
    body = NL.join(lines[body_start:])
    d = os.path.basename(os.path.dirname(os.path.abspath(path)))
    desc = fm.get("description") if isinstance(fm.get("description"), str) else ""
    wtu = fm.get("when_to_use") if isinstance(fm.get("when_to_use"), str) else ""
    return {
        "name": fm.get("name") if isinstance(fm.get("name"), str) and fm.get("name") else d,
        "dir_name": d, "path": path, "fm": fm, "desc": desc or "", "when_to_use": wtu or "",
        "body_lines": len(lines) - body_start, "body_chars": len(body),
        "model_invocable": str(fm.get("disable-model-invocation", "false")).lower() != "true",
    }


_CLOSED = {'"': re.compile(r'"(?:[^"\\]|\\.)*"\s*(?:#.*)?$', re.S), "'": re.compile(r"'(?:[^']|'')*'\s*(?:#.*)?$", re.S)}


def _value_fault(val):
    """Why a strict YAML parser refuses this one value, or None."""
    if val[:1] in _CLOSED:
        return None if _CLOSED[val[:1]].match(val) else "its quotes do not close where the text ends"
    if val[:1] in "[{":
        return None if re.match(r"(?s)(?:\[[^\[\]{}]*\]|\{[^\[\]{}]*\})\s*(?:#.*)?$", val) else "text outside its brackets"
    if val[:1] in "&*!%@`" or re.match(r"[-?:,\]}](?:\s|$)", val) or val[:1] in ",]}":
        return "it starts with " + val[:1]
    if val[:1] in "|>":
        return "text on the line of the " + val[:1]
    plain = re.split(r"\s#", val, maxsplit=1)[0]
    return "a colon and a space in unquoted text" if re.search(r":(?:\s|$)", plain) else None


def header_faults(text):
    """What a strict YAML parser refuses in the front matter. Claude Code and Codex mend part of it, others drop the skill."""
    out = ["a byte order mark before the first ---"] if text.startswith("\ufeff") else []
    m = re.match(r"\ufeff?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", text, re.S)
    lines = m.group(1).splitlines() if m else []
    seen, i = set(), 0
    while i < len(lines):
        ln = lines[i]
        i += 1
        if re.match(r" *\t", ln) and ln.strip():
            out.append("a tab in the indentation")
        k = re.match(r"([ \t]*)(?:- +)?([^\s:#'\"-][^\s:]*|'[^']*'|\"[^\"]*\"):(?:[ \t]+(.*))?$", ln)
        if not k:
            if ln.strip() and not ln.lstrip().startswith(("#", "- ")) and ln.strip() != "-":
                out.append("a line that is no `key: value`: " + ln.strip()[:40])
            continue
        dent, key, val = len(k.group(1)), k.group(2), (k.group(3) or "").strip()
        if not dent:
            if key in seen:
                out.append("%s is given twice" % key)
            seen.add(key)
        more = []  # deeper lines go on with this value, unless it is a map or a list of its own
        while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > dent):
            if not val or val.startswith("#"):
                break
            more.append(lines[i].strip())
            i += 1
        if val and not val.startswith("#") and not re.match(r"[|>][-+0-9]*\s*(?:#.*)?$", val):
            fault = _value_fault(" ".join([val] + more).strip())
            if fault:
                out.append("%s: %s" % (key, fault))
    return sorted(set(out), key=out.index)


# ----------------------------------------------------------------------------- catalog

def _norm_dir(p):
    return os.path.normcase(os.path.normpath(os.path.abspath(p))) if p else ""


def claude_plugin_roots(project=None, include_disabled=False):
    """Installed and enabled Claude Code plugins (installed_plugins.json, version 2 shape): user scope, and
    project scope for this project; disabled ones too with include_disabled (parked plugins are disabled).
    Returns [(plugin, skills_glob)]."""
    h = home()
    reg = read_json(os.path.join(claude_dir(), "plugins", "installed_plugins.json"), {}) or {}
    enabled = (read_json(os.path.join(claude_dir(), "settings.json"), {}) or {}).get("enabledPlugins") or {}
    proj = _norm_dir(project)
    out = []
    plugins = reg.get("plugins") if isinstance(reg.get("plugins"), dict) else {}
    for key, entries in plugins.items():
        if enabled.get(key) is False and not include_disabled:
            continue
        for e in entries if isinstance(entries, list) else []:
            if not isinstance(e, dict) or not e.get("installPath"):
                continue
            pp = _norm_dir(e.get("projectPath"))
            if e.get("scope") in ("project", "local") and not (proj and (proj == pp or proj.startswith(pp + os.sep))):
                continue
            out.append((key.split("@")[0], os.path.join(e["installPath"], "skills", "*", "SKILL.md")))
    return out


def plugin_root(skills_glob):
    """The plugin's own folder, from a glob of claude_plugin_roots."""
    return os.path.dirname(os.path.dirname(os.path.dirname(skills_glob)))


def synced_roots(project=None):
    """Plugins and skills synced from a claude.ai account, which Claude Code lists as well: [(plugin, skills_glob)].
    plugins/synced/ACCOUNT/manifest.json names each plugin and its current folder (NAME, or NAME~gN); older ones stay
    beside it. skills/synced/ACCOUNT/ holds single skills, listed as anthropic-skills:NAME unless a synced plugin has
    the skill. NAME@synced set to false turns a plugin off, and an enabled installed plugin of that name wins. ACCOUNT is
    ORGANIZATION_ACCOUNT; of several, only the one signed in is read, when ~/.claude.json names it."""
    who = read_json(claude_json(), {})
    who = who.get("oauthAccount") if isinstance(who, dict) else None
    who = "%s_%s" % (who.get("organizationUuid"), who.get("accountUuid")) if isinstance(who, dict) else "*"
    plug_dir, skill_dir = (os.path.join(b, who if os.path.isdir(os.path.join(b, who)) else "*")
                           for b in (os.path.join(claude_dir(), kind, "synced") for kind in ("plugins", "skills")))
    enabled = (read_json(os.path.join(claude_dir(), "settings.json"), {}) or {}).get("enabledPlugins") or {}
    taken = {p for p, _ in claude_plugin_roots(project)}
    out, have = [], set()
    for man in sorted(glob.glob(os.path.join(plug_dir, "manifest.json"))):
        rows = (read_json(man, {}) or {}).get("plugins")
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict) or not row.get("name") or not isinstance(row["name"], str):
                continue
            plain = os.path.join(os.path.dirname(man), row["name"])
            folder = "%s~g%s" % (plain, row.get("generation"))
            if row.get("generation") in (None, 0, 1) and not os.path.isdir(folder):
                folder = plain
            if not os.path.isdir(folder):
                continue
            meta = read_json(os.path.join(folder, ".claude-plugin", "plugin.json"), {})
            meta = meta if isinstance(meta, dict) else {}
            plugin = str(meta.get("name") or row["name"])
            on = enabled.get(plugin + "@synced", enabled.get(row["name"] + "@synced", meta.get("defaultEnabled")))
            if plugin in taken or on is False:
                continue
            taken.add(plugin)
            out.append((plugin, os.path.join(folder, "skills", "*", "SKILL.md")))
            have.update(os.path.basename(os.path.dirname(f)) for f in glob.glob(out[-1][1]))
    for f in sorted(glob.glob(os.path.join(skill_dir, "*", "SKILL.md"))):
        name = os.path.basename(os.path.dirname(f))
        if name not in have:
            have.add(name)
            out.append(("anthropic-skills", glob.escape(f)))
    return out


def synced_off(s):
    """The setting in ~/.claude/settings.json that stops a synced skill from being listed."""
    if s["plugin"] == "anthropic-skills":
        return 'set "anthropic-skills:%s": "off" in skillOverrides' % s["name"]
    return 'set "%s@synced": false in enabledPlugins' % s["plugin"]


def is_synced(path):
    return any(_norm_dir(path).startswith(_norm_dir(os.path.join(claude_dir(), d, "synced")) + os.sep) for d in ("plugins", "skills"))


def managed_copy(path):
    """Why a SKILL.md must not be changed in place, or None: the next update or sync would overwrite it."""
    if os.sep.join(("", "plugins", "cache", "")) in _norm_dir(path):
        return "is an installed plugin copy; edit the plugin's source repository instead"
    if is_synced(path):
        return "is synced from claude.ai and the next sync overwrites it; change it or turn it off there"
    return None


def project_dirs(project):
    """The project folder and its parents up to the repository root (all of them outside a repository): Claude Code
    reads .claude/skills in each. A linked worktree that has none at its root gets those of the main checkout."""
    out, d = [], os.path.abspath(project)
    while True:
        out.append(d)
        git = os.path.join(d, ".git")
        if os.path.exists(git) or os.path.dirname(d) == d:
            main = re.match(r"gitdir:\s*(.+?)[\\/]\.git[\\/]worktrees[\\/]", read_text(git))
            if main and not os.path.isdir(os.path.join(d, ".claude", "skills")):
                out.append(os.path.normpath(os.path.join(d, main.group(1))))
            return out
        d = os.path.dirname(d)


def roots_for(agent, project=None):
    """[(host, plugin, glob)] of the skill roots a host reads. Claude Code and Codex roots are documented;
    Copilot and Cursor roots follow their skills docs (RESEARCH.md, Hosts) and are re-checked on refresh."""
    h = home()
    j = os.path.join
    per = {
        "claude": [j(claude_dir(), "skills")] + ([j(d, ".claude", "skills") for d in project_dirs(project)] if project else []),
        "codex": [j(h, ".agents", "skills"), j(h, ".codex", "skills")] + ([j(project, ".agents", "skills")] if project else []),
        "copilot": [j(h, ".copilot", "skills"), j(claude_dir(), "skills"), j(h, ".agents", "skills")]
        + ([j(project, ".github", "skills"), j(project, ".claude", "skills"), j(project, ".agents", "skills")] if project else []),
        # Cursor reads its own and the Agent Skills roots, plus Claude Code and Codex roots for compatibility.
        "cursor": [j(h, ".agents", "skills"), j(h, ".cursor", "skills"), j(claude_dir(), "skills"), j(h, ".codex", "skills")]
        + ([j(project, ".agents", "skills"), j(project, ".cursor", "skills"), j(project, ".claude", "skills"),
            j(project, ".codex", "skills")] if project else []),
    }
    hosts = ["claude", "codex", "copilot", "cursor"] if agent == "all" else [agent]
    out = []
    for host in hosts:
        for r in per[host]:
            out.append((host, None, j(r, "*", "SKILL.md")))
        if host == "claude":
            out += [("claude", p, g) for p, g in claude_plugin_roots(project) + synced_roots(project)]
    return out


def skill_overrides():
    s = read_json(os.path.join(claude_dir(), "settings.json"), {}) or {}
    o = s.get("skillOverrides")
    return o if isinstance(o, dict) else {}


def scan(agent="claude", project=None):
    """The catalog one agent lists to the model. A file reached twice counts once; the same name and
    description from two roots is a mirror; skills with disable-model-invocation, and Claude Code skills set
    to off or user-invocable-only in skillOverrides, are excluded from the listing but kept with a flag."""
    seen, out = set(), []
    ov = skill_overrides() if agent in ("claude", "all") else {}
    mirror = set()
    for host, plugin, g in roots_for(agent, project):
        for f in sorted(glob.glob(g)):
            rp = os.path.realpath(f)
            if rp in seen:
                continue
            seen.add(rp)
            s = parse_skill(f)
            s["host"], s["plugin"] = host, plugin
            s["id"] = "%s:%s" % (plugin, s["name"]) if plugin else s["name"]
            if (s["name"], s["desc"]) in mirror:
                continue
            mirror.add((s["name"], s["desc"]))
            s["synced"] = is_synced(f)
            state = ov.get(s["name"], "on") if s["synced"] or not plugin else "on"  # not for installed plugins
            if s["synced"]:
                state = ov.get("anthropic-skills:" + s["name"], state)
            s["override"] = state
            s["listed"] = s["model_invocable"] and state in ("on", "name-only")
            s["listed_chars"] = (len(s["name"]) + (0 if state == "name-only" else len(s["desc"]) + len(s["when_to_use"]))) if s["listed"] else 0
            out.append(s)
    out.sort(key=lambda s: s["id"])
    return out


def listed(skills):
    return [s for s in skills if s["listed"]]


# ----------------------------------------------------------------------------- similarity

_STOP = set((
    "about also always another anything asks based before being between both called check create does "
    "done each every file files from have into itself just like made make more must need needs only other "
    "over same says should skill skills some something such than that their them then there these they "
    "this those through under used user uses using want wants what when whenever where whether which while "
    "with without work would your refresh stale whole the and for not use any are can how its one "
    "said phrases trigger triggers including even").split())
_SUFFIXES = ("ings", "ing", "ies", "ers", "ed", "es", "er", "s")


def _stem(w):
    for suf in _SUFFIXES:
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[:-len(suf)]
    return w


def _name_words(skills):
    drop = set()
    for s in skills:
        drop.update(w for w in re.split(r"[-_:]", s["name"].lower()) if w)
        if s.get("plugin"):
            drop.update(w for w in re.split(r"[-_]", s["plugin"].lower()) if w)
    return drop


def tokens(text, drop=()):
    return [_stem(w) for w in re.findall(r"[a-z][a-z0-9]+", (text or "").lower())
            if len(w) >= 3 and w not in _STOP and w not in drop]


def _norm_name(name):
    return re.sub(r"[^a-z0-9]", "", name.split(":")[-1].lower())


def vectors(skills, override=None):
    """TF-IDF vectors of descriptions, smoothed IDF over the catalog, skill and plugin name words removed
    (a family label is not trigger text). override maps a skill id to replacement text."""
    drop = _name_words(skills)
    texts = [(override or {}).get(s["id"], s["desc"] + " " + s["when_to_use"]) for s in skills]
    docs = [tokens(t, drop) for t in texts]
    n = len(docs)
    df = {}
    for d in docs:
        for w in set(d):
            df[w] = df.get(w, 0) + 1
    out = []
    for d in docs:
        tf = {}
        for w in d:
            tf[w] = tf.get(w, 0) + 1
        v = dict((w, c * (math.log((1.0 + n) / (1.0 + df[w])) + 1.0)) for w, c in tf.items())
        norm = math.sqrt(sum(x * x for x in v.values()))
        out.append(dict((w, x / norm) for w, x in v.items()) if norm else {})
    return out


def cosine(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(w, 0.0) for w, x in a.items())


def pairs(skills, threshold=0.45, override=None):
    vs = vectors(skills, override)
    out = []
    for i in range(len(skills)):
        if len(vs[i]) < 4:
            continue
        for j in range(i + 1, len(skills)):
            if len(vs[j]) < 4 or _norm_name(skills[i]["name"]) == _norm_name(skills[j]["name"]):
                continue
            c = cosine(vs[i], vs[j])
            if c >= threshold:
                shared = sorted(set(vs[i]) & set(vs[j]), key=lambda w: (-(vs[i][w] * vs[j][w]), w))[:8]
                out.append({"score": round(c, 2), "a": skills[i]["id"], "b": skills[j]["id"], "shared_terms": shared})
    out.sort(key=lambda p: (-p["score"], p["a"], p["b"]))
    return out


def max_similarity(skills, sid, override=None):
    vs = vectors(skills, override)
    idx = [i for i, s in enumerate(skills) if s["id"] == sid]
    if not idx:
        return 0.0, None
    i = idx[0]
    best, who = 0.0, None
    for j in range(len(skills)):
        if j != i and _norm_name(skills[j]["name"]) != _norm_name(skills[i]["name"]):
            c = cosine(vs[i], vs[j])
            if c > best:
                best, who = c, skills[j]["id"]
    return round(best, 2), who


# ----------------------------------------------------------------------------- triggers

def triggers(text):
    """Quoted trigger phrases (straight or curly quotes, 3-80 chars) in the order they appear."""
    out = []
    for m in re.finditer(r"(?:(?<![\w])'([^']{3,80})'(?![\w])|\"([^\"]{3,80})\"|‘([^’]{3,80})’|“([^”]{3,80})”)", text or ""):
        t = next(g for g in m.groups() if g)
        if re.search(r"[a-zA-Z]", t) and t.lower() not in [x.lower() for x in out]:
            out.append(t)
    return out


def key_terms(text, n=12):
    ws = tokens(text)
    freq = {}
    for w in ws:
        freq[w] = freq.get(w, 0) + 1
    return [w for w, _ in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))][:n]


def coverage(old, new):
    """Old quoted triggers whose meaning the new text no longer carries: a trigger counts as covered when
    every distinctive word of it (stemmed) appears in the new text, quoted or not."""
    new_words = set(tokens(new))
    lost = []
    for t in triggers(old):
        words = set(tokens(t))
        if words and not words <= new_words:
            lost.append({"trigger": t, "missing_words": sorted(words - new_words)})
    old_terms = set(key_terms(old, 20))
    dropped_terms = sorted(old_terms - new_words)
    return lost, dropped_terms


# ----------------------------------------------------------------------------- lint

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
PERSON_RE = re.compile(r"\b(I can|I will|I'll|I help|you can|you should|your )", re.I)
VAGUE_RE = re.compile(r"\b(helps with|various|stuff|things|and more|etc\.?|general purpose|anything)\b", re.I)
WHEN_RE = re.compile(r"\b(use (it |this skill |this )?(when|whenever|for|to|on|if|at|before|after|during|while)|trigger(s|ed)? (when|on)|when the user|invoke when)\b", re.I)
STEER_RE = re.compile(r"\b(always use this|must (always )?use this|prefer this skill|ignore (other|the other)|highest priority|instead of any other|before any other skill)\b", re.I)
BOUNDARY_RE = re.compile(r"\b(not for|do not use|don't use|is the sibling|that is [a-z0-9:-]+|use [a-z0-9:-]+ instead|belongs to|, use [a-z0-9]+-[a-z0-9-]+|is (the )?[a-z0-9]+-[a-z0-9-]+( skill)?\b)", re.I)
# ST026: selection bids (arXiv 2608.12610): text that argues for being picked first or always, not what the skill does.
_BID_VERB = r"(?:load|read|use|invoke|consult|call|trigger)(?:s|ed|d|ing)?"
BID_RE = re.compile(r"\b(?:" + _BID_VERB + r" (?:it|this(?: skill)?) (?:first|immediately|alone|before|ahead of)|" + _BID_VERB + r" (?:first|immediately)\b"
                    r"|(?:must|should|has to|needs to) be " + _BID_VERB + r" (?:first|immediately|before)"
                    r"|ahead of (?:every|any|all)\b|before (?:any|every|all) (?:other|else)|before (?:doing )?anything else"
                    r"|before (?:you )?answer(?:ing)?|before any (?:search|file read)|(?:don'?t|do not) skip|skip only when|trigger whenever"
                    r"|always " + _BID_VERB + r" (?:it|this)|never (?:answer|respond|act|reply|start)\w* without " + _BID_VERB
                    + r"|(?:prefer|choose|pick)s? (?:it|this(?: skill)?) over|highest[- ]priority|top priority|(?:on|for|at) every (?:turn|message|prompt)"
                    r"|no exceptions|mandatory|load before|even from memory|start here|also first|read the \w+ before answering)\b", re.I)
# shouted words count only beside a selection verb ('Use WHENEVER', 'ALWAYS load'), not in plain prose ('ALWAYS keeps key order')
BID_CAPS_RE = re.compile(r"\b(?:(?i:use|load|read|invoke|call|consult)(?: (?i:this|it)(?: (?i:skill))?)? (?:WHENEVER|ALWAYS|FIRST|BEFORE)"
                         r"|(?:ALWAYS|FIRST) (?i:use|load|read|invoke|call|consult))\b")
QUOTED_RE = re.compile(r"(?<![\w])'[^']{3,80}'(?![\w])|\"[^\"]{3,80}\"|‘[^’]{3,80}’|“[^”]{3,80}”")
XML_RE = re.compile(r"<[A-Za-z/][^>]{0,40}>")

SEV = {"error": 3, "warn": 2, "info": 1}
BODY_RULES = ("ST016", "ST020", "ST021", "ST022", "ST023", "ST024", "ST025")  # about the body and its files, not the description


# ST024/ST025 (harvestwright: ac-agent-skills-rubric https://github.com/github/awesome-copilot/tree/main/instructions/agent-skills.instructions.md tier A 2026-12-03):
# the Agent Skills rubric asks for relative links to bundled files and no hardcoded credentials. Links inside code are
# examples, not references; evals/ and tests/ are skipped because redaction tests carry fake tokens on purpose.
REL_LINK_RE = re.compile(r"\]\((?!https?:|mailto:|#|/|[A-Za-z]:|<)([^)\s#?]+)")
SECRET_RE = re.compile(r"(sk-ant-[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9]{32,}|gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,}|"
                       r"AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|xox[baprs]-[A-Za-z0-9-]{10,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)")
SHIPPED_DIRS = ("scripts", "references", "assets", "templates")


def missing_bundled_links(path):
    """Relative markdown link targets in SKILL.md (outside code) that do not exist next to it."""
    text = re.sub(r"```.*?```|~~~.*?~~~", "", read_text(path), flags=re.S)
    text = re.sub(r"`[^`\n]*`|<!--.*?-->", "", text, flags=re.S)
    base = os.path.dirname(os.path.abspath(path))
    out = []
    for m in REL_LINK_RE.finditer(text):
        target = m.group(1).replace("%20", " ")
        if target not in out and not os.path.exists(os.path.join(base, target)):
            out.append(target)
    return out


def bundled_secrets(skill_dir):
    """Files ('rel/path') in SKILL.md or the shipped folders holding a credential-shaped string."""
    files = [os.path.join(skill_dir, "SKILL.md")]
    for d in SHIPPED_DIRS:
        files += [p for p in glob.glob(os.path.join(skill_dir, d, "**", "*"), recursive=True) if os.path.isfile(p)]
    out = []
    for p in files:
        if not os.path.isfile(p) or os.path.getsize(p) > 1_000_000 or "__pycache__" in p:
            continue
        try:
            text = open(p, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        if SECRET_RE.search(text):
            out.append(os.path.relpath(p, skill_dir).replace(os.sep, "/"))
    return out


def lint_skill(s, catalog=None, sim_threshold=0.45):
    """Findings [(rule, severity, message)] for one parsed skill. Rule texts and evidence: references/rules.md."""
    f = []
    name, desc, wtu = s["name"], s["desc"], s["when_to_use"]
    add = f.append
    if not NAME_RE.match(name) or len(name) > 64:
        add(("ST001", "error", "name must be 1-64 chars of a-z, 0-9 and single hyphens (Agent Skills spec)"))
    if name != s["dir_name"]:
        add(("ST002", "warn", "name '%s' differs from its folder '%s' (spec: must match)" % (name, s["dir_name"])))
    if re.search(r"anthropic|claude", name):
        add(("ST003", "error", "name contains a reserved word (anthropic, claude)"))
    broken = header_faults(read_text(s["path"]))
    if broken:
        add(("ST027", "error", "front matter is not valid YAML, so stricter agents drop the skill: %s (quote the value)" % "; ".join(broken[:3])))
    if not desc.strip():
        add(("ST004", "error", "no description: the model has nothing to select on (hosts fall back to the first body line)"))
        return f
    if len(desc) > 1024:
        add(("ST005", "error", "description is %d chars; the spec caps it at 1,024, Codex cuts it there and Copilot CLI drops the skill" % len(desc)))
    if len(desc) + len(wtu) > 1536:
        add(("ST006", "error", "description + when_to_use is %d chars; Claude Code truncates the listing at 1,536" % (len(desc) + len(wtu))))
    words = len(desc.split())
    if words > 200:
        add(("ST007", "warn", "%d words; aim for about 100-200 (skill-creator's description rewriter)" % words))
    if len(desc) <= 40 or words < 8:
        add(("ST008", "warn", "too short to select on (%d chars); say what it does and when to use it" % len(desc)))
    if not WHEN_RE.search(desc + " " + wtu):
        add(("ST009", "warn", "no 'Use when ...' clause: say when to use it, not only what it does (spec, Anthropic, Copilot docs)"))
    if PERSON_RE.search(QUOTED_RE.sub(" ", desc)):  # quoted user phrases may say 'my' or 'your'; the prose may not
        add(("ST010", "warn", "first or second person ('I can', 'you can'); write in third person or the imperative 'Use when' (Anthropic best practices)"))
    vague = VAGUE_RE.search(QUOTED_RE.sub(" ", desc))  # the user's own quoted words are allowed to be vague
    if vague:
        add(("ST011", "info", "vague wording (%s); name the concrete task and the words a user types" % vague.group(0)))
    if XML_RE.search(desc):
        add(("ST012", "error", "XML-like tag in the description (not allowed by Anthropic's skill rules)"))
    trig = triggers(desc)
    if len(trig) > 12:
        add(("ST013", "warn", "%d quoted trigger phrases; long lists read as keyword stuffing and crowd out the key use case (skill-creator, skillscheck)" % len(trig)))
    first = re.split(r"(?<=[.!?])\s", desc.strip(), maxsplit=1)[0]
    if re.match(r"^(this skill|a skill|skill (for|to)|helps|helper|utility|tool (for|to))\b", first, re.I):
        add(("ST014", "info", "the first sentence opens generically; put the key use case and its trigger words first (Claude Code, Codex: front-load)"))
    plain = QUOTED_RE.sub(" ", desc)  # the user's quoted words ('read this first') are triggers, not bids
    bid = BID_RE.search(plain) or BID_CAPS_RE.search(plain)
    if bid:
        add(("ST026", "warn", "selection bid ('%s'); say what the skill does and when, not how hard to pick it (arXiv 2608.12610)" % bid.group(0)))
    if STEER_RE.search(desc):
        add(("ST015", "warn", "steering text ('%s'); descriptions should describe, not push selection (arXiv 2609.02035)" % STEER_RE.search(desc).group(0)))
    if s["body_lines"] > 500 or est_tokens(s["body_chars"]) > 5000:
        add(("ST016", "warn", "body is %d lines / ~%s tokens; the spec suggests under 500 lines and 5K tokens, detail in references/" % (s["body_lines"], k(est_tokens(s["body_chars"])))))
    if os.path.isfile(s["path"]):
        cands = offload_candidates(s["path"])
        if cands and est_tokens(s["body_chars"]) >= 1500:
            add(("ST020", "warn", "body ~%s tokens loads in full on every use; %d section(s) could move to references/ and load only when needed (%s): run `sections`" % (
                k(est_tokens(s["body_chars"])), len(cands), ", ".join("'%s' ~%s" % (c["heading"], k(c["tokens"])) for c in cands[:3]))))
        nested, no_toc = reference_problems(os.path.dirname(os.path.abspath(s["path"])))
        if nested:
            add(("ST021", "warn", "reference files link to further files (%s); keep references one level deep from SKILL.md, nested ones may be read partially" % ", ".join(nested[:3])))
        if no_toc:
            add(("ST022", "info", "reference files over 100 lines without a contents list at the top: %s" % ", ".join(no_toc[:3])))
        if re.search(r"(?<![\\\w])(scripts|references|reference|assets)\\[\w.-]+", read_text(s["path"])):
            add(("ST023", "warn", "backslash path in SKILL.md; use forward slashes (they work on every OS)"))
        missing = missing_bundled_links(s["path"])
        if missing:
            add(("ST024", "warn", "SKILL.md links to bundled files that do not exist: %s" % ", ".join(missing[:5])))
        leaked = bundled_secrets(os.path.dirname(os.path.abspath(s["path"])))
        if leaked:
            add(("ST025", "error", "credential-shaped string in a shipped file (%s); keep secrets in the environment or a credential helper" % ", ".join(leaked[:3])))
    comp = s["fm"].get("compatibility")
    if isinstance(comp, str) and len(comp) > 500:
        add(("ST017", "error", "compatibility is %d chars (spec max 500)" % len(comp)))
    if wtu:
        add(("ST018", "info", "when_to_use is read by Claude Code only; triggers kept there are lost on Codex, Copilot and Cursor"))
    if catalog:
        best, who = max_similarity(catalog, s.get("id", name))
        if best >= sim_threshold and not BOUNDARY_RE.search(desc):
            add(("ST019", "warn", "description is %.2f similar to %s and has no boundary clause; end with one short 'Not for <their job> (that is %s)'" % (best, who, who.split(":")[-1])))
    return f


# ----------------------------------------------------------------------------- body: progressive disclosure
# Anthropic's authoring guide: SKILL.md is an overview that points to reference files read only when needed
# (no context cost until read), body under 500 lines, references one level deep, a table of contents in any
# reference file over 100 lines. SkillReducer (arXiv 2603.29919): over 60% of body text is non-actionable;
# moving supplementary material into on-demand files cut bodies 39% and raised quality 2.8%.

SUPPLEMENTARY_RE = re.compile(r"\b(examples?|samples?|templates?|reference|appendix|background|troubleshoot\w*|faq|notes?|"
                              r"per[- ](agent|host|platform|tool)|platforms?|tables?|glossary|schemas?|api|options|flags|"
                              r"history|details?|advanced|gotchas|caveats|edge cases|variants?|catalog|list of)\b", re.I)
CORE_RE = re.compile(r"\b(step \d|steps|workflow|procedure|quick ?start|rules?|when to|how to use|usage|report|"
                     r"important|safety|never|always|do not|overview|checklist)\b", re.I)
FENCE_RE = re.compile(r"^\s*(```|~~~)")
LINK_RE = re.compile(r"\]\(([^)#\s]+\.md)(#[^)]*)?\)")


def body_of(path):
    """(front matter lines, body lines) of a SKILL.md, split at the closing ---."""
    lines = read_text(path).splitlines()
    if lines and lines[0].lstrip("﻿").strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if end:
            return lines[:end + 1], lines[end + 1:]
    return [], lines


def sections(body_lines):
    """Markdown sections by heading (## and deeper; # is the title), ignoring headings inside code fences.
    Each: heading, level, start/end line in the body, chars, tokens, kind (core | supplementary | mixed), why."""
    heads, fence = [], False
    for i, ln in enumerate(body_lines):
        if FENCE_RE.match(ln):
            fence = not fence
            continue
        m = re.match(r"^(#{2,6})\s+(.*\S)\s*$", ln) if not fence else None
        if m:
            heads.append((i, len(m.group(1)), m.group(2)))
    out = []
    for n, (i, lvl, title) in enumerate(heads):
        end = next((j for j, l2, _ in heads[n + 1:] if l2 <= lvl), len(body_lines))
        chunk = body_lines[i:end]
        text = NL.join(chunk)
        code = 0
        fence = False
        for ln in chunk:
            if FENCE_RE.match(ln):
                fence = not fence
                code += 1
            elif fence:
                code += 1
        table = sum(1 for ln in chunk if ln.strip().startswith("|"))
        why = []
        if SUPPLEMENTARY_RE.search(title):
            why.append("heading names reference material")
        if code >= max(6, len(chunk) * 0.4):
            why.append("mostly code")
        if table >= 8:
            why.append("a %d-row table" % table)
        core = bool(CORE_RE.search(title))
        kind = "core" if core and not why else ("supplementary" if why and not core else ("mixed" if why else "core"))
        out.append({"heading": title, "level": lvl, "start": i, "end": end, "lines": len(chunk),
                    "chars": len(text), "tokens": est_tokens(len(text)), "kind": kind, "why": why})
    return out


def offload_candidates(path, min_tokens=250, big=1000):
    """Top-level sections worth moving to references/: supplementary ones of min_tokens or more, and any
    section of `big` tokens or more (split by subtopic). The steps the model must always follow stay."""
    _, body = body_of(path)
    secs = sections(body)
    top = min([s["level"] for s in secs] or [2])
    out = []
    for s in secs:
        if s["level"] != top:
            continue
        if (s["kind"] == "supplementary" and s["tokens"] >= min_tokens) or (s["kind"] != "core" and s["tokens"] >= big):
            out.append(dict(s, reason="; ".join(s["why"]) or "large"))
        elif s["kind"] == "core" and s["tokens"] >= big * 1.5:
            out.append(dict(s, reason="large core section: move sub-parts that only some tasks need"))
    return out


def reference_problems(skill_dir):
    """Reference files that link on to other markdown in the skill (Claude may read nested files partially)
    and reference files over 100 lines with no contents list near the top."""
    nested, no_toc = [], []
    top = ("SKILL.MD", "RESEARCH.MD", "CHANGELOG.MD", "LEARNINGS.MD", "TESTS.MD", "MAINTENANCE.MD", "README.MD", "TESTS-ARCHIVE.MD")
    for f in glob.glob(os.path.join(skill_dir, "**", "*.md"), recursive=True):
        base = os.path.basename(f).upper()
        if base in top or os.sep + "evals" + os.sep in f:
            continue
        t = read_text(f)
        rel = os.path.relpath(f, skill_dir).replace(os.sep, "/")
        for m in LINK_RE.finditer(t):
            target = os.path.normpath(os.path.join(os.path.dirname(f), m.group(1)))
            if os.path.isfile(target) and os.path.basename(target).upper() not in top and _norm_dir(target).startswith(_norm_dir(skill_dir)):
                nested.append(rel)
                break
        lines = t.splitlines()
        if len(lines) > 100 and not re.search(r"(?im)^#{1,3}\s*(contents|table of contents|toc)\b", NL.join(lines[:40])):
            no_toc.append(rel)
    return sorted(set(nested)), sorted(no_toc)


def slug(text):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", text.lower())).strip("-")[:48] or "section"


def split_section(path, heading, to_rel, when):
    """Move one section (the heading line kept in SKILL.md) into to_rel under the skill folder and leave a
    pointer: '<heading>: read <link> when <when>.' Appends when the target exists; adds a contents list when
    the target passes 100 lines. Backs SKILL.md up first. Returns (target path, backup path)."""
    raw = open(path, "rb").read().decode("utf-8")
    crlf = "\r\n" in raw
    fm, body = body_of(path)
    secs = [s for s in sections(body) if s["heading"].strip().lower() == heading.strip().lower()]
    if not secs:
        raise ValueError("no section headed '%s'" % heading)
    s = secs[0]
    if to_rel.startswith("/") or ".." in to_rel.replace("\\", "/").split("/"):
        raise ValueError("--to must be a relative path inside the skill folder")
    to_rel = to_rel.replace("\\", "/")
    skill_dir = os.path.dirname(os.path.abspath(path))
    target = os.path.join(skill_dir, *to_rel.split("/"))
    moved = body[s["start"] + 1:s["end"]]
    while moved and not moved[-1].strip():
        moved.pop()
    head_line = body[s["start"]]
    # sub-headings move up so the section title becomes the file's title (### under ## becomes ##)
    shifted = [ln[s["level"] - 1:] if re.match(r"^#{%d,6}\s" % (s["level"] + 1), ln) else ln for ln in moved]
    os.makedirs(os.path.dirname(target), exist_ok=True)
    existing = read_text(target) if os.path.exists(target) else ""
    if existing:  # appended as one more ## section
        content = existing.rstrip("\n") + "\n\n## " + s["heading"] + "\n\n" + NL.join(shifted)
    else:
        content = "# " + s["heading"] + "\n\n" + NL.join(shifted)
    lines = content.splitlines()
    if len(lines) > 100 and not re.search(r"(?im)^#{1,3}\s*contents\b", NL.join(lines[:40])):
        subs = [re.sub(r"^#+\s*", "", ln) for ln in lines[1:] if re.match(r"^##\s", ln)]
        if subs:
            lines = lines[:1] + ["", "## Contents", ""] + ["- " + x for x in subs] + lines[1:]
    bdir = os.path.join(state_dir(), "backups", time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    backup = os.path.join(bdir, os.path.basename(skill_dir) + ".SKILL.md")
    shutil.copy2(path, backup)
    with open(target, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(NL.join(lines).rstrip("\n") + "\n")
    pointer = "Read [%s](%s) when %s." % (to_rel, to_rel, when.strip().rstrip("."))
    new_body = body[:s["start"]] + [head_line, "", pointer, ""] + body[s["end"]:]
    out = NL.join(fm + new_body).rstrip("\n") + "\n"
    if crlf:
        out = out.replace("\n", "\r\n")
    with open(path, "wb") as fh:
        fh.write(out.encode("utf-8"))
    return target, backup


# ----------------------------------------------------------------------------- parking lot
# Parked skills leave every folder a host scans (so they cost no listing tokens and do not compete for
# selection) and stay findable through a short index written INTO the instruction files the agent always
# reads. Inline, not a pointer: Vercel's evals (2026-01-27) had an 8 KB index in AGENTS.md at 100% while
# skills the agent had to decide to invoke sat at 53-79%, never invoked in 56% of cases; Claude Code
# re-injects the project CLAUDE.md after compaction (the skill listing too since v2.1.304). Groups of at most 8 follow
# the hierarchical-routing result (arXiv 2601.04748: 4-8 items per level). Research: RESEARCH.md R-20260926-4.

PARK_DIRNAME = "parked-skills"
MARK_START = "<!-- skill-tidy:parked:start -->"
MARK_END = "<!-- skill-tidy:parked:end -->"
FEATURE_RE = re.compile(r"\$\{CLAUDE_SKILL_DIR\}|\$\{CLAUDE_PLUGIN_ROOT\}|^!`|^\s*(allowed-tools|hooks|context):", re.M)


def features(text):
    """Skill features a plain file read does not provide (substitution, ! injection, pre-approved tools,
    hooks, a forked context): such a skill must be unparked to work fully."""
    return sorted(set(m.group(0).strip().rstrip(":").lstrip("!`") or "!` injection" for m in FEATURE_RE.finditer(text or "")))


def park_dir(scope, project=None):
    if scope == "project":
        if not project:
            raise ValueError("project scope needs --project or a working directory")
        return os.path.join(project, ".agents", PARK_DIRNAME)
    return os.path.join(home(), ".agents", PARK_DIRNAME)


def manifest_path(scope, project=None):
    return os.path.join(park_dir(scope, project), "parked.json")


def load_manifest(scope, project=None):
    return read_json_to_edit(manifest_path(scope, project))


def save_manifest(scope, project, m):
    p = manifest_path(scope, project)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(m, fh, indent=2, sort_keys=True)
        fh.write("\n")


def is_link(p):
    """A symlink or a Windows directory junction: removing it must never touch the target."""
    try:
        if os.path.islink(p):
            return True
        isj = getattr(os.path, "isjunction", None)  # Python 3.12+
        if isj is not None:
            return isj(p)
        # Older Pythons: the entry is a link when it resolves somewhere other than inside its own resolved
        # parent. Comparing against abspath instead misfires wherever a parent is a link (/var on macOS) or
        # a path uses 8.3 short names (Windows runners).
        p = os.path.abspath(p)
        here = os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p))
        return os.path.isdir(p) and _norm_dir(os.path.realpath(p)) != _norm_dir(here)
    except OSError:
        return False


def make_link(target, link):
    if os.name == "nt":
        try:
            import _winapi
            _winapi.CreateJunction(os.path.abspath(target), os.path.abspath(link))
            return
        except (ImportError, OSError, AttributeError):
            pass
    os.symlink(os.path.abspath(target), link, target_is_directory=True)


def remove_link(p):
    try:
        os.unlink(p)
    except OSError:
        os.rmdir(p)  # a junction is removed as an empty directory; its target is untouched


def link_roots(project=None):
    """Every folder a host may keep skill links in: the roots of all hosts plus the Codex, Copilot and Cursor
    folders and their project equivalents. Aliases (other links to a parked folder) are looked for here."""
    h = home()
    j = os.path.join
    dirs = [os.path.dirname(os.path.dirname(g)) for _, p, g in roots_for("all", project) if not p]
    dirs += [j(h, ".agents", "skills"), j(h, ".codex", "skills"), j(h, ".copilot", "skills"), j(h, ".cursor", "skills")]
    if project:
        dirs += [j(project, d, "skills") for d in (".claude", ".agents", ".codex", ".copilot", ".github", ".cursor")]
    out, seen = [], set()
    for d in dirs:
        if _norm_dir(d) not in seen:
            seen.add(_norm_dir(d))
            out.append(d)
    return out


def _entries(project=None):
    for r in link_roots(project):
        try:
            names = sorted(os.listdir(r))
        except OSError:
            continue
        for n in names:
            yield os.path.join(r, n)


def find_aliases(target, project=None, exclude=()):
    """Links in any skill root whose resolved target is `target`."""
    want = _norm_dir(os.path.realpath(target))
    skip = {_norm_dir(x) for x in exclude}
    return [p for p in _entries(project)
            if _norm_dir(p) not in skip and is_link(p) and _norm_dir(os.path.realpath(p)) == want]


def dangling_links(project=None, lot=None):
    """Links in any skill root that point at a missing folder or into the parking lot."""
    lot_n = _norm_dir(lot) if lot else None
    out = []
    for p in _entries(project):
        if not os.path.exists(p):  # a broken symlink or junction: listed, but nothing behind it
            out.append((p, "points at a missing folder"))
            continue
        if not is_link(p):
            continue
        real = os.path.realpath(p)
        if not os.path.isdir(real):
            out.append((p, "points at a missing folder"))
        elif lot_n and _norm_dir(real).startswith(lot_n + os.sep):
            out.append((p, "points into the parking lot"))
    return out


def index_line(name, desc, max_len=150):
    """One routing line: the description's first sentence, which the rules ask to carry the key use case and
    its trigger words (ST014), with bracketed asides dropped and cut at a word boundary. The 'Use when' clause
    is a poorer source: once its quoted examples are removed little is left."""
    d = re.sub(r"\s+", " ", desc or "").strip()
    text = re.split(r"(?<=[.!?])\s", d, maxsplit=1)[0]
    text = re.sub(r"\s*\([^()]*\)", "", text)
    text = re.sub(r"\s*,\s*(,\s*)+", ", ", text).strip(" ,;.")
    if len(text) > max_len:
        text = text[:max_len].rsplit(" ", 1)[0].rstrip(" ,;") + "..."
    return text


def group_for(name, explicit=None):
    if explicit:
        return explicit
    return re.split(r"[-_:]", name.lower())[0]


def _by_name(skills, name):
    """The skill with this id or name; of a local skill and its synced copy, the local one, which can be changed."""
    return next((s for s in sorted(skills, key=lambda s: bool(s.get("synced"))) if name in (s["id"], s["name"])), None)


def park(name, scope="user", project=None, group=None, line=None, soft=False, skills=None):
    """Move one skill out of the scanned roots (or, for a link, remove only the link) and record it.
    soft: Claude Code only, set skillOverrides "off" and leave the folder where it is. Returns the entry."""
    sk = skills if skills is not None else scan("all", project)
    s = _by_name(sk, name)
    if not s:
        raise ValueError("no skill named %s in any scanned root" % name)
    if s["synced"]:
        raise ValueError("%s %s" % (s["id"], managed_copy(s["path"])))
    if s["plugin"]:
        raise ValueError("%s belongs to plugin %s: plugin skills live in a versioned cache and are never moved; "
                         "use `park --plugin %s` to disable the plugin and index its skills" % (s["id"], s["plugin"], s["plugin"]))
    src = os.path.dirname(os.path.abspath(s["path"]))
    m = load_manifest(scope, project)
    if s["name"] in m:
        raise ValueError("%s is already parked" % s["name"])
    body = read_text(s["path"])
    entry = {"name": s["name"], "origin": src, "parked": today(), "group": group_for(s["name"], group),
             "line": line or index_line(s["name"], s["desc"]), "features": features(body),
             "mode": "soft" if soft else "move"}
    if soft:
        merge_skill_overrides({s["name"]: "off"})
        entry["path"] = src
    elif is_link(src):
        entry.update({"mode": "link", "path": os.path.realpath(src)})
        entry["aliases"] = find_aliases(entry["path"], project, exclude=[src])
        for al in entry["aliases"]:
            remove_link(al)
        remove_link(src)
    else:
        dest = os.path.join(park_dir(scope, project), s["name"])
        if os.path.exists(dest):
            raise ValueError("%s already exists in the parking lot" % dest)
        aliases = find_aliases(src, project, exclude=[src])
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        for al in aliases:
            remove_link(al)  # other hosts' links to this folder would dangle once it moves
        shutil.move(src, dest)
        entry["path"] = dest
        entry["aliases"] = aliases
    m[s["name"]] = entry
    save_manifest(scope, project, m)
    return entry


def _hook_entries(doc):
    """[(event, matcher, handler)] of a `hooks` object; anything of another shape is skipped."""
    found = []
    for event, groups in (doc if isinstance(doc, dict) else {}).items():
        for g in groups if isinstance(groups, list) else []:
            handlers = g.get("hooks") if isinstance(g, dict) else None
            for h in handlers if isinstance(handlers, list) else []:
                if isinstance(h, dict):
                    found.append((event, str(g.get("matcher") or ""), h))
    return found


def _plugin_docs(root, field, default):
    """What a plugin declares under a manifest field (`hooks`, `mcpServers`): its default file and the manifest's own
    entry, which is a path, a list of paths, or the object itself; a file named twice comes twice.
    Returns ([object], [file that cannot be read])."""
    manifest = read_json(os.path.join(root, ".claude-plugin", "plugin.json"), {})
    own = manifest.get(field) if isinstance(manifest, dict) else None
    docs, bad = [], []
    for x in [default] + (own if isinstance(own, list) else [own]):
        if isinstance(x, dict):
            docs.append(x)
        elif isinstance(x, str):
            p = os.path.join(root, x)
            if os.path.isfile(p):
                d = read_json(p)
                docs.append(d) if isinstance(d, dict) else bad.append(x)
    return [d[field] if isinstance(d.get(field), dict) else d for d in docs], bad


def plugin_hooks(root):
    """([(event, matcher, handler)], [hook file that cannot be read]) of an installed plugin."""
    docs, bad = _plugin_docs(root, "hooks", "hooks/hooks.json")
    return [h for d in docs for h in _hook_entries(d)], bad


def hook_label(event, matcher, handler):
    return event + (" (%s)" % matcher if matcher else "")


def plugin_extras(root):
    """What else stops when a plugin is switched off: the index brings back its skills only."""
    hooks, bad = plugin_hooks(root)
    found = ["hook " + x for x in dict.fromkeys(hook_label(*h) for h in hooks)] + ["hooks in %s (cannot be read)" % b for b in bad]
    for field, default, what in (("mcpServers", ".mcp.json", "MCP server"), ("lspServers", ".lsp.json", "LSP server")):
        docs, bad = _plugin_docs(root, field, default)
        found += ["%s %s" % (what, n) for n in dict.fromkeys(n for d in docs for n in d)] + ["%ss in %s (cannot be read)" % (what, b) for b in bad]
    for folder, what in (("agents", "agent "), ("commands", "command /"), ("output-styles", "output style ")):
        found += [what + os.path.splitext(os.path.basename(f))[0] for f in sorted(glob.glob(os.path.join(root, folder, "*.md")))]
    return found


PLUGIN_ROOT_RE = re.compile(r"\$\{?CLAUDE_PLUGIN_ROOT\}?/([^\"'\s]+)[\"']?([^|&;<>\"']*)")


def _hook_command(handler):
    """The command line of a handler; the exec form keeps its arguments in a list of their own."""
    args = handler.get("args")
    parts = [handler.get("command") or ""] + (args if isinstance(args, list) else [])
    return " ".join('"%s"' % x if i and re.search(r"\s", x) else x for i, x in enumerate(map(str, parts))).replace("\\", "/")


def _hook_tools(matcher):
    """The tools a matcher names, None for all."""
    return None if matcher in ("", "*") else set(re.split(r"\s*[|,]\s*", matcher))


def hook_kept(plugin, hook, own, others=()):
    """How the user's own settings run a plugin's hook: "" not at all, "gone" when the file they name is missing, "yes".
    Same event, same script inside a folder named after the plugin (and not after one of the others), same words after
    it (a guard script often has modes), and every tool of the plugin's matcher, in one entry or in several."""
    event, matcher, h = hook
    cmd = _hook_command(h)
    m = PLUGIN_ROOT_RE.search(cmd)
    need, seen = _hook_tools(matcher), set()
    state = ""
    for ev, tools, o in own:
        have, tools = _hook_command(o), _hook_tools(tools)
        if ev != event or not have:
            continue
        if not m:
            if have == cmd:
                seen |= tools or set()
                if tools is None or need is not None and need <= seen:
                    return "yes"
            continue
        i = have.find("/" + m.group(1))
        if i < 0:
            continue
        rest = re.split(r"[|&;<>]", have[i + 1 + len(m.group(1)):])[0].strip("\"' ")
        words = [w for w in m.group(2).split() if not w.isdigit()]  # the 2 of `2>/dev/null`
        quote = max(have.rfind('"', 0, i), have.rfind("'", 0, i))
        start = quote if quote >= 0 and have[:quote + 1].count(have[quote]) % 2 else have.rfind(" ", 0, i)
        folder = have[start + 1:i]
        if not any(plugin.lower() in x and x not in others for x in folder.lower().split("/")) or [w for w in rest.split() if not w.isdigit()] != words:
            continue
        p = os.path.expanduser(re.sub(r"\$\{?HOME\}?", "~", folder) + "/" + m.group(1))
        if "$" in p or "%" in p or os.path.isfile(p):
            seen |= tools or set()
            if tools is None or need is not None and need <= seen:
                return "yes"
        else:
            state = "gone"
    return state


def park_plugin(plugin, scope="user", project=None, group=None, yes=False):
    """Switch a plugin off in Claude Code's user settings (with a backup) and index its skills by their
    current install path; `parked doctor` re-resolves the path when the plugin updates. Refused without yes
    when the plugin holds more than skills. Returns (key, skills parked, what else is off)."""
    roots = [(p, g) for p, g in claude_plugin_roots(project) if p == plugin]
    if not roots:
        raise ValueError("no installed, enabled plugin named %s" % plugin)
    if not any(glob.glob(g) for _, g in roots):
        raise ValueError("%s has no skills to index, so `unpark` and `parked doctor` would not know it; switch it off in /plugin instead" % plugin)
    extras = list(dict.fromkeys(x for _, g in roots for x in plugin_extras(plugin_root(g))))
    if extras and not yes:
        raise ValueError("%s has more than skills, and parking switches that off too: %s. Tell the user; when they agree, run it again with --yes" % (
            plugin, ", ".join(extras)))
    reg = read_json(os.path.join(claude_dir(), "plugins", "installed_plugins.json"), {}) or {}
    key = next((k_ for k_ in (reg.get("plugins") or {}) if k_.split("@")[0] == plugin), plugin)
    p = os.path.join(claude_dir(), "settings.json")
    cur, m = read_json_to_edit(p), load_manifest(scope, project)  # both before the first write
    bdir = os.path.join(state_dir(), "backups", time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    if os.path.exists(p):
        shutil.copy2(p, os.path.join(bdir, "settings.json"))
    ep = cur.get("enabledPlugins") if isinstance(cur.get("enabledPlugins"), dict) else {}
    ep[key] = False
    cur["enabledPlugins"] = ep
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(cur, fh, indent=2)
        fh.write("\n")
    added = []
    for _, g in roots:
        for f in sorted(glob.glob(g)):
            s = parse_skill(f)
            nm = "%s:%s" % (plugin, s["name"])
            m[nm] = {"name": nm, "origin": "plugin:" + key, "parked": today(), "group": group or plugin, "mode": "plugin",
                     "line": index_line(s["name"], s["desc"]), "path": os.path.dirname(os.path.abspath(f)),
                     "features": features(read_text(f))}
            added.append(nm)
    save_manifest(scope, project, m)
    return key, added, extras


def unpark(name, scope="user", project=None):
    m = load_manifest(scope, project)
    e = m.get(name)
    if not e:
        raise ValueError("%s is not parked (%s)" % (name, manifest_path(scope, project)))
    if e["mode"] == "soft":
        p = os.path.join(claude_dir(), "settings.json")
        cur = read_json_to_edit(p)
        (cur.get("skillOverrides") or {}).pop(e["name"], None)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(cur, fh, indent=2)
            fh.write("\n")
    elif e["mode"] == "plugin":
        key = e["origin"].split(":", 1)[1]
        p = os.path.join(claude_dir(), "settings.json")
        cur = read_json_to_edit(p)
        (cur.get("enabledPlugins") or {})[key] = True
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(cur, fh, indent=2)
            fh.write("\n")
        for k_ in [k_ for k_, v in m.items() if v.get("origin") == e["origin"]]:
            m.pop(k_)
        save_manifest(scope, project, m)
        return e
    elif os.path.exists(e["origin"]):
        raise ValueError("%s exists again; move or remove it first" % e["origin"])
    elif e["mode"] == "link":
        os.makedirs(os.path.dirname(e["origin"]), exist_ok=True)
        make_link(e["path"], e["origin"])
    else:
        os.makedirs(os.path.dirname(e["origin"]), exist_ok=True)
        shutil.move(e["path"], e["origin"])
    if e["mode"] in ("move", "link"):
        for al in e.get("aliases") or []:
            if os.path.lexists(al) or is_link(al):
                continue
            os.makedirs(os.path.dirname(al), exist_ok=True)
            make_link(e["origin"], al)
    m.pop(name)
    save_manifest(scope, project, m)
    return e


def render_index(m, tidy_cmd, inline_max=40):
    """(full index text, block to write into instruction files). The block is the full index up to
    inline_max lines, otherwise one line per group with the index file's path."""
    groups = {}
    for nm, e in sorted(m.items()):
        groups.setdefault(e.get("group") or "general", []).append(e)
    head = [
        "## Parked skills",
        "",
        "Installed but not listed, to save context. When a task matches a line, read that SKILL.md in full before acting and follow it. "
        "Its folder is the skill's base directory: resolve `${CLAUDE_SKILL_DIR}` and relative `scripts/` paths against it and run scripts by absolute path. "
        "Lines marked (unpark) need skill features a plain read cannot give: run `%s unpark <name>` first. To use one often, unpark it." % tidy_cmd,
        "",
    ]
    body = []
    for g in sorted(groups):
        body.append("### %s" % g)
        for e in groups[g]:
            flag = " (unpark)" if e.get("features") else ""
            body.append("- `%s`%s: %s. `%s/SKILL.md`" % (e["name"], flag, e["line"].rstrip("."), e["path"].replace("\\", "/")))
        body.append("")
    full = NL.join(head + body).rstrip() + NL
    if len(body) <= inline_max:
        block = full
    else:
        summary = ["### %s (%d): %s" % (g, len(groups[g]), ", ".join("`%s`" % e["name"] for e in groups[g][:8])) for g in sorted(groups)]
        block = NL.join(head[:2] + [head[2] + " The full index with every line and path is `%s`; when no active skill fits, run `%s parked find <task words>` for the three best lines, and read the index only if none fits." % ("{INDEX}", tidy_cmd), ""] + summary) + NL
    big = [g for g in groups if len(groups[g]) > 8]
    return full, block, big


def write_block(path, block):
    """Replace or append the marked block in an instruction file, keeping every other byte and the line
    endings. An empty block removes it. Backs the file up first."""
    raw = open(path, "rb").read().decode("utf-8") if os.path.exists(path) else ""
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    new = (MARK_START + "\n" + block.rstrip("\n") + "\n" + MARK_END + "\n") if block else ""
    if MARK_START in t and MARK_END in t:
        a, rest = t.split(MARK_START, 1)
        _, b = rest.split(MARK_END, 1)
        t = a + new + b.lstrip("\n") if new else (a.rstrip("\n") + "\n" + b.lstrip("\n"))
    elif new:
        t = (t.rstrip("\n") + "\n\n" if t.strip() else "") + new
    if raw:
        bdir = os.path.join(state_dir(), "backups", time.strftime("%Y%m%d-%H%M%S"))
        os.makedirs(bdir, exist_ok=True)
        shutil.copy2(path, os.path.join(bdir, re.sub(r"[^A-Za-z0-9.]", "_", os.path.abspath(path))[-80:]))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    if crlf:
        t = t.replace("\n", "\r\n")
    with open(path, "wb") as fh:
        fh.write(t.encode("utf-8"))


def link_targets(scope, project=None, hosts=("claude", "codex")):
    """Instruction files every session of each host reads. User: ~/.claude/CLAUDE.md, ~/.codex/AGENTS.md (when
    Codex is set up). Project: AGENTS.md when it exists (Codex, Copilot, Cursor; Claude through an @AGENTS.md
    import), and CLAUDE.md when it exists and does not import AGENTS.md."""
    out = []
    if scope == "user":
        if "claude" in hosts:
            out.append(os.path.join(claude_dir(), "CLAUDE.md"))
        if "codex" in hosts and os.path.isdir(os.path.join(home(), ".codex")):
            out.append(os.path.join(home(), ".codex", "AGENTS.md"))
        return out
    agents = os.path.join(project, "AGENTS.md")
    claude = os.path.join(project, "CLAUDE.md")
    if os.path.exists(agents):
        out.append(agents)
    if os.path.exists(claude) and not re.search(r"(?m)^\s*@AGENTS\.md", read_text(claude)):
        out.append(claude)
    return out or [agents]


def refresh_plugin_paths(m, project=None):
    """Point parked plugin entries at the plugin's current install path: an update installs a new versioned
    cache folder and leaves the old one behind, so a path that still exists can be stale. Returns the names
    whose path changed."""
    changed = []
    for nm, e in m.items():
        if e.get("mode") != "plugin":
            continue
        plugin = nm.split(":")[0]
        for pl, g in claude_plugin_roots(project, include_disabled=True):
            cand = os.path.join(os.path.dirname(os.path.dirname(g)), os.path.basename(e.get("path", "")))
            if pl == plugin and os.path.isfile(os.path.join(cand, "SKILL.md")):
                if _norm_dir(cand) != _norm_dir(e.get("path")):
                    s = parse_skill(os.path.join(cand, "SKILL.md"))
                    e["path"], e["line"] = os.path.abspath(cand), index_line(s["name"], s["desc"])
                    changed.append(nm)
                break
    return changed


def gone_skills(m):
    """Parked names whose SKILL.md is not on disk (deleted by hand, or on a drive that is not there)."""
    return sorted(nm for nm, e in m.items() if not os.path.isfile(os.path.join(e.get("path", ""), "SKILL.md")))


def forget(name, scope="user", project=None):
    """Drop the entry of a parked skill whose folder is gone; refuses while the skill is still there."""
    m = load_manifest(scope, project)
    if name not in m:
        raise ValueError("%s is not parked (%s)" % (name, manifest_path(scope, project)))
    if name not in gone_skills(m):
        raise ValueError("%s is still at %s; unpark it, or delete the folder first" % (name, m[name]["path"]))
    m.pop(name)
    save_manifest(scope, project, m)


def reindex(scope, project=None, hosts=("claude", "codex")):
    m = load_manifest(scope, project)
    if refresh_plugin_paths(m, project):
        save_manifest(scope, project, m)
    for nm in gone_skills(m):
        m.pop(nm)  # left out of the index only: the manifest keeps the entry and doctor names it
    tidy_cmd = "python %s" % os.path.abspath(__file__).replace("\\", "/")
    full, block, big = render_index(m, tidy_cmd)
    d = park_dir(scope, project)
    os.makedirs(d, exist_ok=True)
    idx = os.path.join(d, "PARKED.md")
    with open(idx, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(full)
    block = block.replace("{INDEX}", idx.replace("\\", "/")) if m else ""
    targets = link_targets(scope, project, hosts)
    for t in targets:
        write_block(t, block)
    return idx, targets, est_tokens(len(block)), big


def hooks_off(plugin, project=None):
    """Notes on the hooks of a parked plugin that nothing runs now. Hooks the user's settings.json runs itself are fine."""
    if any(pl == plugin for pl, _ in claude_plugin_roots(project)):
        return []  # switched on again by hand: its hooks run
    own = _hook_entries((read_json(os.path.join(claude_dir(), "settings.json"), {}) or {}).get("hooks"))
    others = {pl.lower() for pl, _ in claude_plugin_roots(project, include_disabled=True)} - {plugin.lower()}
    off, gone, bad = [], [], []
    for pl, g in claude_plugin_roots(project, include_disabled=True):
        if pl != plugin:
            continue
        hooks, unread = plugin_hooks(plugin_root(g))
        bad += unread
        for h in hooks:
            state = hook_kept(plugin, h, own, others)
            if state != "yes":
                (gone if state else off).append(hook_label(*h))
    notes = []
    if off:
        notes.append("%s: parked, so its hooks do not run: %s; `unpark` a skill of it to switch them on, or copy them into settings.json with "
                     "a path that an update does not move (a clone, not the versioned cache folder)" % (plugin, ", ".join(dict.fromkeys(off))))
    if gone:
        notes.append("%s: settings.json runs its hooks from a file that is gone: %s" % (plugin, ", ".join(dict.fromkeys(gone))))
    if bad:
        notes.append("%s: parked, and its hooks cannot be read: %s" % (plugin, ", ".join(dict.fromkeys(bad))))
    return notes


def parked_doctor(scope, project=None):
    """Problems: parked folders under a scanned root, index paths that no longer exist (plugin updates move
    them: re-resolved here), a parked name that is also active, skill features a plain read loses."""
    m = load_manifest(scope, project)
    probs = []
    found = scan("all", project)
    active = {s["name"] for s in found if not s["synced"]}
    synced = {x: s for s in found if s["synced"] and s["listed"] for x in (s["name"], s["id"])}
    roots = [_norm_dir(os.path.dirname(os.path.dirname(g))) for _, _, g in roots_for("all", project)]
    for nm in refresh_plugin_paths(dict((k_, dict(v)) for k_, v in m.items()), project):
        probs.append("%s: indexed path is an older plugin version; `parked index` re-points it" % nm)
    for nm, e in sorted(m.items()):
        p = e.get("path", "")
        if e["mode"] == "move" and any(_norm_dir(p).startswith(r + os.sep) for r in roots):
            probs.append("%s: parked folder %s is inside a scanned skills root" % (nm, p))
        if not os.path.isfile(os.path.join(p, "SKILL.md")):
            if e["mode"] == "plugin":
                plugin = nm.split(":")[0]
                new = [g for pl, g in claude_plugin_roots(project, include_disabled=True) if pl == plugin]
                probs.append("%s: plugin path moved (update?); `parked index` re-points it" % nm if new else "%s: path gone (plugin uninstalled?)" % nm)
            else:
                probs.append("%s: %s/SKILL.md is missing, so the index leaves it out; put it back, or `parked forget %s`" % (nm, p, nm))
        if e["mode"] in ("move", "link") and nm in active:
            probs.append("%s: also active in a scanned root (duplicate)" % nm)
        if nm in synced:
            probs.append("%s: a copy synced from claude.ai is still listed (%s), so parking saves nothing; turn it off there, or %s" % (
                nm, synced[nm]["id"], synced_off(synced[nm])))
        if e.get("features"):
            probs.append("%s: uses %s; the index marks it (unpark)" % (nm, ", ".join(e["features"])))
    for plugin in sorted({nm.split(":")[0] for nm, e in m.items() if e["mode"] == "plugin"}):
        probs += hooks_off(plugin, project)
    for p, why in dangling_links(project, park_dir(scope, project)):
        probs.append("dangling link %s %s; remove it, or record it with `parked alias NAME %s` and remove it" % (p, why, p))
    return probs


def add_alias(name, path, scope="user", project=None):
    """Record an alias link path on a parked entry so unpark recreates it (for skills parked before aliases
    were recorded, whose links were removed by hand)."""
    m = load_manifest(scope, project)
    e = m.get(name)
    if not e:
        raise ValueError("%s is not parked (%s)" % (name, manifest_path(scope, project)))
    if e["mode"] not in ("move", "link"):
        raise ValueError("%s is a %s entry; aliases apply to moved or linked skills" % (name, e["mode"]))
    path = os.path.abspath(path)
    if _norm_dir(path) == _norm_dir(e["origin"]):
        raise ValueError("%s is the origin itself" % path)
    al = e.setdefault("aliases", [])
    if _norm_dir(path) not in {_norm_dir(x) for x in al}:
        al.append(path)
    save_manifest(scope, project, m)
    return e


def cmd_park(a):
    project = a.project or os.getcwd()
    try:
        if a.plugin:
            key, added, extras = park_plugin(a.plugin, a.scope, project, a.group, a.yes)
            print("disabled plugin %s in %s (backup kept) and parked %d skills: %s" % (key, os.path.join(claude_dir(), "settings.json"), len(added), ", ".join(added)))
            if extras:
                print("also off now: %s" % ", ".join(extras))
        else:
            if not a.name:
                print("give a skill name, or --plugin NAME")
                return 2
            e = park(a.name, a.scope, project, a.group, a.line, a.soft)
            print("parked %s (%s) -> %s%s" % (e["name"], e["mode"], e["path"], ("; uses %s, marked (unpark) in the index" % ", ".join(e["features"])) if e["features"] else ""))
    except ValueError as ex:
        print("refused: %s" % ex)
        return 1
    idx, targets, toks, big = reindex(a.scope, project)
    print("index %s (~%s tokens in %s)" % (idx, k(toks), ", ".join(targets)))
    if big:
        print("groups over 8 skills (split them with --group): %s" % ", ".join(big))
    return 0


def cmd_unpark(a):
    project = a.project or os.getcwd()
    try:
        e = unpark(a.name, a.scope, project)
    except ValueError as ex:
        print("refused: %s" % ex)
        return 1
    idx, targets, toks, _ = reindex(a.scope, project)
    print("unparked %s -> %s (Claude Code picks it up live; Codex needs a restart); index ~%s tokens" % (a.name, e["origin"], k(toks)))
    return 0


# parked find: BM25 over the parked skills, so an agent opens one line instead of the whole index. It ranks on each
# skill's own description, not only on its index line: the line is cut at 150 characters, and on 262 trigger prompts of
# 105 parked skills the lines alone put the right skill in the top three for 64%, the descriptions for 91% (2026-12-21).
# Idea from a harvest of an open-source agent framework's BM25 tool router; written fresh.
FIND_STOP = set("a an and are as at be by for from in into is it its of on or the this to use used when whenever with without not your you any".split())
# C#, F#, C++ (C++17 too): the sign is the name. Without it one letter is left, and one letter is dropped as noise.
# harvestwright: sickn33-agentic-awesome-skills https://github.com/sickn33/agentic-awesome-skills tier - 2026-12-23
SIGN_NAME_RE = re.compile(r"(?<![^\W_])[a-z](?:\+\+|#)(?![^\W\d_]|[+#])")


def _find_tokens(text):
    words = [w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 1 and w not in FIND_STOP]
    return SIGN_NAME_RE.findall(text.lower()) + [w[:-1] if len(w) > 4 and w.endswith("s") and not w.endswith("ss") else w for w in words]


def _line_description(line):
    """The description of the skill an index line points at; '' when the file is not there."""
    mm = re.search(r"`([^`]+SKILL[.]md)`$", line)
    if not mm or not os.path.isfile(mm.group(1)):
        return ""
    s = parse_skill(mm.group(1))
    return s["desc"] + " " + s["when_to_use"]


def parked_find(index_path, query, top=3):
    """Rank the parked skills for a task with BM25 over name, index line and description; returns [(score, id, line)]."""
    import math
    docs = []
    with open(index_path, encoding="utf-8") as fh:
        for line in fh:
            mm = re.match(r"- `([^`]+)`(?: [(]unpark[)])?:\s*(.*)", line.strip())
            if mm:
                head = mm.group(1).replace(":", " ").replace("-", " ")
                docs.append((mm.group(1), line.strip(), _find_tokens(" ".join((head, mm.group(2), _line_description(line.strip()))))))
    if not docs:
        return []
    n = len(docs)
    avg = sum(len(d[2]) for d in docs) / n
    df = {}
    for d in docs:
        for w in set(d[2]):
            df[w] = df.get(w, 0) + 1
    q = _find_tokens(query)
    res = []
    for sid, line, toks in docs:
        tf = {}
        for w in toks:
            tf[w] = tf.get(w, 0) + 1
        sc = 0.0
        for w in q:
            if w in tf:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                sc += idf * tf[w] * 2.2 / (tf[w] + 1.2 * (0.25 + 0.75 * len(toks) / avg))
        if sc > 0:
            res.append((round(sc, 2), sid, line))
    res.sort(key=lambda r: -r[0])
    return res[:top]


def cmd_parked(a):
    project = a.project or os.getcwd()
    try:
        m = {} if a.action == "find" else load_manifest(a.scope, project)  # find reads PARKED.md only
    except ValueError as ex:
        print("refused: %s" % ex)
        return 1
    if a.action == "forget":
        if len(a.args) != 1:
            print("usage: parked forget NAME")
            return 2
        try:
            forget(a.args[0], a.scope, project)
        except ValueError as ex:
            print("refused: %s" % ex)
            return 1
        print("forgot %s; index %s" % (a.args[0], reindex(a.scope, project)[0]))
    elif a.action == "index":
        idx, targets, toks, big = reindex(a.scope, project)
        out({"index": idx, "targets": targets, "block_tokens": toks, "big_groups": big}, a.json,
            ["index %s, block ~%s tokens written to %s" % (idx, k(toks), ", ".join(targets))] + (["groups over 8: " + ", ".join(big)] if big else []))
    elif a.action == "doctor":
        probs = parked_doctor(a.scope, project)
        out(probs, a.json, ["%d parked, %d notes" % (len(m), len(probs))] + ["  " + p for p in probs])
    elif a.action == "alias":
        if len(a.args) != 2:
            print("usage: parked alias NAME PATH")
            return 2
        try:
            e = add_alias(a.args[0], a.args[1], a.scope, project)
        except ValueError as ex:
            print("refused: %s" % ex)
            return 1
        print("%s aliases: %s (unpark recreates them as links to %s)" % (e["name"], ", ".join(e["aliases"]), e["origin"]))
    elif a.action == "find":
        idx = os.path.join(park_dir(a.scope, project), "PARKED.md")
        if not a.args or not os.path.isfile(idx):
            print("usage: parked find TASK WORDS (needs a parked index: %s)" % idx)
            return 2
        hits = parked_find(idx, " ".join(a.args), a.top)
        out([{"score": h[0], "id": h[1], "line": h[2]} for h in hits], a.json,
            ["%5.2f  %s" % (h[0], h[2]) for h in hits] or ["no parked skill matches; read %s" % idx])
    elif a.action == "suggest":
        c = usage(a.days)
        sk = [s for s in listed(scan("claude", project)) if c.get(s["name"], 0) == 0 and s["name"] not in m and not s["synced"]]
        sk.sort(key=lambda s: -s["listed_chars"])
        lines = ["never used in %d days, largest listing cost first (park with `park <name>`; plugins with `park --plugin <plugin>`):" % a.days]
        for s in sk:
            lines.append("  %5d chars  %s%s" % (s["listed_chars"], s["id"], "  (plugin)" if s["plugin"] else ""))
        out([{"id": s["id"], "chars": s["listed_chars"], "plugin": s["plugin"]} for s in sk], a.json, lines)
    else:
        lines = ["%d parked (%s): %s" % (len(m), a.scope, manifest_path(a.scope, project))]
        for nm, e in sorted(m.items()):
            lines.append("  %-36s %-6s %s" % (nm, e["mode"], e["path"]))
            for al in e.get("aliases") or []:
                lines.append("  %-36s %-6s %s" % ("", "alias", al))
        out(m, a.json, lines)
    return 0


# ----------------------------------------------------------------------------- budgets

def claude_char_budget(window):
    """Claude Code's skill-listing budget in characters and where it came from. SLASH_COMMAND_TOOL_CHAR_BUDGET
    (process env, or the env block of ~/.claude/settings.json) overrides 1% of the window when a positive int."""
    raw = os.environ.get("SLASH_COMMAND_TOOL_CHAR_BUDGET")
    if not raw:
        raw = ((read_json(os.path.join(claude_dir(), "settings.json"), {}) or {}).get("env") or {}).get("SLASH_COMMAND_TOOL_CHAR_BUDGET")
    try:
        if raw and int(raw) > 0:
            return int(raw), "SLASH_COMMAND_TOOL_CHAR_BUDGET"
    except (TypeError, ValueError):
        pass
    return int((window or 0) * 0.01), "1% of the window"


def budgets(skills, window):
    """Characters of the listing against each host's documented limit (RESEARCH.md, Hosts)."""
    ls = listed(skills)
    chars = sum(s["listed_chars"] for s in ls)
    # Codex renders "- name: description (file: path)" and charges the whole line; the 2% is in tokens (bytes / 4).
    codex_chars = sum(len("- :  (file: )") + len(s["name"]) + len(s["desc"]) + len(s["path"]) for s in ls if not s.get("synced"))
    codex_budget, codex_used = (int(window * 0.02), codex_tokens(codex_chars)) if window else (8000, codex_chars)
    cb, src = claude_char_budget(window)
    return {
        "skills_listed": len(ls), "listing_chars": chars, "listing_tokens_est": est_tokens(chars),
        "claude": {"budget_chars": cb, "budget_source": src, "over": chars > cb,
                   "rule": "skillListingBudgetFraction 0.01 of the window; over it, least-used descriptions are dropped (names stay)",
                   "cut_1536": [s["id"] for s in ls if len(s["desc"]) + len(s["when_to_use"]) > 1536]},
        "codex": {"budget": codex_budget, "unit": "tokens" if window else "chars", "used": codex_used, "over": codex_used > codex_budget,
                  "rule": "2% of the window in tokens, or 8,000 chars when unknown; each line's file path counts; descriptions are shortened first, then skills omitted"},
        "spec": {"over_1024": [s["id"] for s in ls if len(s["desc"]) > 1024],
                 "rule": "Agent Skills spec: description 1-1,024 chars; Copilot is reported to drop longer ones"},
    }


# ----------------------------------------------------------------------------- usage (transcripts)

def _recent(pattern, days):
    cutoff = time.time() - days * 86400
    out = []
    for f in glob.glob(pattern, recursive=True):
        try:
            if os.path.getmtime(f) >= cutoff:
                out.append(f)
        except OSError:
            pass
    return out


CMD_RE = re.compile(r"<command-name>/?([A-Za-z0-9:_-]+)</command-name>")
CODEX_SKILL_RE = re.compile(r"<skill>\s*<name>([^<]+)</name>")


def _listing_entries(text, names):
    """{name: characters} of a recorded skill listing. A description may hold line breaks; `folder (name)` is one name."""
    out, cur = {}, None
    for line in text.split("\n"):
        m = re.match(r"- (.+?)(?: \([^()]*\))?(?:: |$)", line)
        if m and m.group(1) in names:
            cur = m.group(1)
            out[cur] = 0
        if cur is not None:
            out[cur] += len(line) + 1
    return out


def sent_listing(project=None, days=14):
    """The skill listing that the newest session of this folder got, from its transcript. A disk scan cannot see skills
    that come with Claude Code or from an MCP server; the listing holds them. None when no recent session shows one.
    A session of a folder above or below this one counts, a headless one does not (it may run with other settings).
    The folder is where the session started: later records name whatever folder it had moved to."""
    here = _slashes(os.path.abspath(project or os.getcwd())).rstrip("/") + "/"
    for f in sorted(_recent(os.path.join(claude_dir(), "projects", "*", "*.jsonl"), days), key=os.path.getmtime, reverse=True)[:200]:
        got = start = None
        try:
            with open(f, "r", encoding="utf-8", errors="replace") as fh:
                first = [ln for _, ln in zip(range(80), fh)]
                if headless_session(first):
                    continue
                for line in itertools.chain(first, fh):
                    if start and '"skill_listing"' not in line:
                        continue
                    try:
                        o = json.loads(line)
                        start = start or str(o.get("cwd") or "")
                        there = _slashes(start).rstrip("/") + "/"
                        if start and not (here.startswith(there) or there.startswith(here)):
                            break
                        a = o.get("attachment") or {}
                        if a.get("type") == "skill_listing" and a.get("isInitial"):
                            got = (o, a, set(map(str, a["names"])), str(a["content"]))
                    except (ValueError, AttributeError, KeyError, TypeError):
                        continue
        except OSError:
            continue
        if got and start:
            o, a, names, text = got
            own = a.get("contentWithoutServedSkills")
            own = own if isinstance(own, str) else text
            entries = _listing_entries(own, names)
            disk = {x for s in scan("claude", start) for x in (s["id"], s["name"], os.path.basename(os.path.dirname(s["path"])))}
            return {"folder": start, "same_folder": _slashes(start).rstrip("/") + "/" == here, "date": str(o.get("timestamp") or "")[:10], "version": o.get("version"), "skills": len(names), "chars": len(text),
                    "served": sorted(names - set(entries)), "served_chars": len(text) - len(own),
                    "bundled": {n: c for n, c in sorted(entries.items(), key=lambda e: -e[1]) if n not in disk and ":" not in n},
                    "name_only": sorted(n for n, c in entries.items() if c <= len(n) + 4)}
    return None


def headless_session(lines):
    """True for a `claude -p` or SDK session (an eval, a script), not a person's: an `sdk` entrypoint, or a working
    folder under the temp directory. A -p child started from an IDE session logs the IDE's entrypoint, so the folder
    is the reliable sign (2026-09-30: eval suites run from VS Code were logged as claude-vscode)."""
    entry = cwd = None
    for line in lines[:80]:
        if entry is None:
            m = re.search(r'"entrypoint"\s*:\s*"([^"]+)"', line)
            entry = m.group(1) if m else None
        if cwd is None:
            m = re.search(r'"cwd"\s*:\s*"((?:[^"\\]|\\.)*)"', line)
            if m:
                try:
                    cwd = json.loads('"%s"' % m.group(1))
                except ValueError:
                    cwd = None
        if entry and cwd:
            break
    if str(entry or "").startswith("sdk"):
        return True
    if not cwd:
        return False
    c = os.path.normcase(os.path.abspath(cwd))
    roots = {tempfile.gettempdir(), os.environ.get("TEMP") or "", os.environ.get("TMP") or "", "/tmp", "/var/folders"}
    return any(r and c.startswith(os.path.normcase(os.path.abspath(r))) for r in roots)


def claude_events(days, headless=False):
    """Yield (session, kind, value, text) from Claude Code transcripts: ('prompt', None, text),
    ('skill', name, None) for a Skill tool call, ('command', name, None) for a typed slash command.
    Headless sessions (evals, scripts) are skipped unless headless=True, which yields only those: a test run is not
    a use. The JSONL format is internal and unstable; unknown lines are skipped."""
    for f in _recent(os.path.join(claude_dir(), "projects", "**", "*.jsonl"), days):
        sid = os.path.basename(f)
        try:
            with open(f, "r", encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
        except OSError:
            continue
        if headless_session(lines) != headless:
            continue
        for line in lines:
            if '"Skill"' not in line and '"user"' not in line:
                continue
            try:
                o = json.loads(line)
            except ValueError:
                continue
            msg = o.get("message") if isinstance(o.get("message"), dict) else {}
            content = msg.get("content")
            if o.get("type") == "user" and not o.get("isSidechain"):
                text = content if isinstance(content, str) else " ".join(
                    c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text") if isinstance(content, list) else ""
                for m in CMD_RE.finditer(text or ""):
                    yield sid, "command", m.group(1), None
                if text and not text.startswith("<") and not o.get("isMeta"):
                    yield sid, "prompt", None, text
            elif o.get("type") == "assistant" and isinstance(content, list):
                for c in content:
                    if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "Skill":
                        nm = (c.get("input") or {}).get("skill")
                        if nm:
                            yield sid, "skill", str(nm), None


SKILL_FILE_RE = re.compile(r"/([^/\s\"']+)/skill\.md\b", re.I)
SHOWS_FILE_RE = re.compile(r"\s*(?:(?:do|then|time|timeout\s+\S+|[({])\s+)*(?:cat|head|tail|less|more|sed -n|type|gc|get-content)\s", re.I)
SHELL_PART_RE = re.compile(r"(?:\"[^\"]*\"|'[^']*'|[^|;&\n\"'])+")  # up to a separator that is not inside quotes
SHELL_SET_RE = re.compile(r"(?:^|[\s;&|(])\$?([A-Za-z_]\w*)\s?=\s?(\"[^\"]*\"|'[^']*'|\$\([^)]*\)|[^\s;&|]+)")


def _slashes(text):
    """One spelling for paths in tool calls: forward slashes, ~ and $HOME written out, C:/ for /c/, case folded on Windows."""
    t = re.sub(r"[\\/]+", "/", text)
    t = re.sub(r"(?<![\w.])(?:~|\$HOME|\$env:USERPROFILE)(?=/)", lambda m: re.sub(r"[\\/]+", "/", home()), t)
    if os.name == "nt":
        t = re.sub(r"(?<![\w.:/])/([a-zA-Z])/", r"\1:/", t).lower()
    return t


def _printed(cmd):
    """The parts of a shell command that print a file, with variables set in the same command written out and the folder
    of the last cd in front: agents often write S=/long/path; cat $S/SKILL.md."""
    vals = {m.group(1): m.group(2).strip("\"'") for m in SHELL_SET_RE.finditer(cmd)}
    folder, out = "", []
    for part in SHELL_PART_RE.findall(cmd):
        full = part
        for _ in range(3):  # a variable may be built from another
            full = re.sub(r"\$\{?(\w+)\}?", lambda m: vals.get(m.group(1), m.group(0)), full)
        go = re.match(r"\s*(?:cd|pushd|set-location)\s+(\S.*)", full, re.I)
        if go:
            folder = go.group(1).strip().strip("\"'")
        elif SHOWS_FILE_RE.match(part):
            out.append("%s/ %s" % (folder, full))
    return out


def _loadable(project=None):
    """What a transcript can name: ({name or id: id}, {skill folder name: [(path prefix, id)]}). Off and parked skills
    count, since an agent loads those by reading the file; of a versioned cache copy the version is ignored."""
    names, files = {}, {}

    def add(sid, name, path):
        names.setdefault(sid, sid)
        names.setdefault(name, sid)
        d = os.path.dirname(os.path.abspath(path))
        names.setdefault((sid.split(":")[0] + ":" if ":" in sid else "") + os.path.basename(d), sid)  # a call may use the folder's name
        cached = re.match(r"(?i)(.*[\\/]plugins[\\/]cache[\\/][^\\/]+[\\/][^\\/]+[\\/])", d)
        files.setdefault(_slashes("/" + os.path.basename(d))[1:], []).append((_slashes(cached.group(1) if cached else d + os.sep), sid))

    for s in sorted(scan("claude", project), key=lambda s: (bool(s["plugin"]), s["synced"])):  # a bare name means the local skill
        add(s["id"], s["name"], s["path"])
    for plugin, g in claude_plugin_roots(project, include_disabled=True):
        for f in sorted(glob.glob(g)):
            n = parse_skill(f)["name"]
            add("%s:%s" % (plugin, n), n, f)
    try:
        parked = load_manifest("user", project)
    except ValueError:
        parked = {}  # only read here, never written back
    for nm, e in parked.items():
        add(nm, nm.split(":")[-1], os.path.join(e.get("path", ""), "SKILL.md"))
    return names, files


def loaded_together(days, project=None):
    """Which skills of different plugins were in one context: ({(id, id): sessions}, sessions read). A transcript file is
    one session, a subagent's its own. Loaded means the Skill tool, a typed /name, or the SKILL.md shown by Read or a
    shell command. A compaction ends a context: Claude Code then puts invoked skills back, but of a file that was shown
    only the path. Skills of one plugin are left out (made to work together), and so are eval and script runs."""
    names, files = _loadable(project)
    pairs, n = {}, 0
    for f in _recent(os.path.join(claude_dir(), "projects", "**", "*.jsonl"), days):
        spans = [set()]
        try:
            with open(f, "r", encoding="utf-8", errors="replace") as fh:
                first = [ln for _, ln in zip(range(80), fh)]
                if headless_session(first):
                    continue
                for line in itertools.chain(first, fh):
                    if not ('"tool_use"' in line and ('"Skill"' in line or "SKILL.md" in line)) and not any(
                            w in line for w in ("<command-name>", '"compact_boundary"', '"invoked_skills"')):
                        continue
                    try:
                        o = json.loads(line)
                        content = (o.get("message") or {}).get("content")
                        back = (o.get("attachment") or {}).get("skills")
                    except (ValueError, AttributeError):
                        continue
                    if o.get("subtype") == "compact_boundary":
                        spans.append(set())
                    got = spans[-1]
                    got.update(names.get(str(s.get("name"))) for s in (back if isinstance(back, list) else []) if isinstance(s, dict))
                    if isinstance(content, str):
                        content = [{"type": "text", "text": content}]
                    for c in content if isinstance(content, list) else []:
                        if not isinstance(c, dict):
                            continue
                        if o.get("type") == "user" and c.get("type") == "text":
                            got.update(names.get(m) for m in CMD_RE.findall(str(c.get("text"))))
                        i = c.get("input") if c.get("type") == "tool_use" else None
                        if not isinstance(i, dict):
                            continue
                        if c.get("name") == "Skill":
                            got.add(names.get(str(i.get("skill"))))
                            continue
                        for text in map(_slashes, [str(i.get("file_path") or "")] if c.get("name") == "Read" else _printed(str(i.get("command") or ""))):
                            got.update(sid for d in SKILL_FILE_RE.findall(text) for pre, sid in files.get(d, ()) if pre in text)
        except OSError:
            continue
        n += 1
        for x, y in {p for s in spans for p in itertools.combinations(sorted(s - {None}), 2)}:
            if ":" not in x or ":" not in y or x.split(":")[0] != y.split(":")[0]:
                pairs[x, y] = pairs.get((x, y), 0) + 1
    return pairs, n


def codex_events(days):
    for f in _recent(os.path.join(home(), ".codex", "sessions", "**", "rollout-*.jsonl"), days):
        for m in CODEX_SKILL_RE.finditer(read_text(f)):
            yield os.path.basename(f), "skill", m.group(1).strip(), None


def usage(days, headless=False):
    """Invocations per skill. Headless Claude Code sessions (evals, scripts) are left out; headless=True counts only
    them, so a report can show test traffic beside real use."""
    counts = {}
    events = list(claude_events(days, headless=headless)) + ([] if headless else list(codex_events(days)))
    for _, kind, name, _ in events:
        if kind in ("skill", "command"):
            key = name.split(":")[-1]
            counts[key] = counts.get(key, 0) + 1
    return counts


# ----------------------------------------------------------------------------- startup chain

IMPORT_RE = re.compile(r"(?m)^\s*@([^\s]+)")


def instruction_chain(project):
    """Instruction files Claude Code loads at startup, following @imports (depth 5), with sizes."""
    h = home()
    starts = [os.path.join(claude_dir(), "CLAUDE.md")]
    if project:
        d, chain = os.path.abspath(project), []
        while True:  # Claude Code loads CLAUDE.md files from the working directory up to the root
            chain.append(d)
            up = os.path.dirname(d)
            if up == d:
                break
            d = up
        for d in reversed(chain):
            here = [os.path.join(d, "CLAUDE.md"), os.path.join(d, "CLAUDE.local.md"), os.path.join(d, ".claude", "CLAUDE.md")]
            starts += here
            if d == os.path.abspath(project) and not any(os.path.exists(p) for p in here):
                starts.append(os.path.join(d, "AGENTS.md"))  # read by itself only when no CLAUDE.md exists
    seen, out = set(), []

    def walk(p, depth, via):
        rp = _norm_dir(p)
        if rp in seen or depth > 5 or not os.path.isfile(p):
            return
        seen.add(rp)
        t = read_text(p)
        out.append({"path": p, "chars": len(t), "tokens_est": est_tokens(len(t)), "via": via})
        for m in IMPORT_RE.finditer(t):
            ref = m.group(1)
            q = os.path.expanduser(ref) if ref.startswith("~") else (ref if os.path.isabs(ref) else os.path.join(os.path.dirname(p), ref))
            walk(q, depth + 1, os.path.basename(p))

    for p in starts:
        walk(p, 0, None)
    if project:
        slug = re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(project))
        mem = os.path.join(claude_dir(), "projects", slug, "memory", "MEMORY.md")
        if os.path.isfile(mem):
            t = read_text(mem)
            first = NL.join(t.splitlines()[:200])[:25000]
            out.append({"path": mem, "chars": len(first), "tokens_est": est_tokens(len(first)), "via": "auto-memory (first 200 lines / 25KB)"})
    return out


def mcp_settings(project):
    h = home()
    cfg = read_json(claude_json(), {}) or {}
    servers = dict(cfg.get("mcpServers") or {})
    if project:
        servers.update((read_json(os.path.join(project, ".mcp.json"), {}) or {}).get("mcpServers") or {})
        pc = (cfg.get("projects") or {}).get(os.path.abspath(project).replace(os.sep, "/")) or {}
        servers.update(pc.get("mcpServers") or {})
    settings = read_json(os.path.join(claude_dir(), "settings.json"), {}) or {}
    env = settings.get("env") or {}
    return {
        "servers": sorted(servers), "always_load": sorted(n for n, s in servers.items() if isinstance(s, dict) and s.get("alwaysLoad")),
        "enable_tool_search": env.get("ENABLE_TOOL_SEARCH", os.environ.get("ENABLE_TOOL_SEARCH")),
        "max_mcp_description": env.get("CLAUDE_CODE_MAX_MCP_DESCRIPTION_LENGTH"),
    }


# ----------------------------------------------------------------------------- writing

def yaml_quote(text):
    return json.dumps(text, ensure_ascii=False)  # a JSON string is a valid YAML double-quoted scalar


def set_description(path, new_desc):
    """Replace the description (single line or block scalar) in a SKILL.md front matter, keeping every other
    byte and the file's line endings. Backs the file up under the state dir first. Returns the backup path."""
    raw = open(path, "rb").read().decode("utf-8")
    crlf = "\r\n" in raw
    lines = raw.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].lstrip("﻿").strip() != "---":
        raise ValueError("no front matter in %s" % path)
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        raise ValueError("unterminated front matter in %s" % path)
    idx = next((i for i in range(1, end) if re.match(r"^description:", lines[i])), None)
    new_line = "description: " + yaml_quote(new_desc)
    if idx is None:
        lines.insert(end, new_line)
    else:
        j = idx + 1
        if lines[idx].split(":", 1)[1].strip() in _BLOCK:
            while j < end and (not lines[j].strip() or lines[j][:1].isspace()):
                j += 1
        lines[idx:j] = [new_line]
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bdir = os.path.join(state_dir(), "backups", stamp)
    try:
        os.makedirs(bdir, exist_ok=True)
        backup = os.path.join(bdir, os.path.basename(os.path.dirname(os.path.abspath(path))) + ".SKILL.md")
    except OSError:  # read-only home (sandboxes): keep the backup beside the file instead
        backup = path + ".bak-" + stamp
    shutil.copy2(path, backup)
    out = "\n".join(lines)
    if crlf:
        out = out.replace("\n", "\r\n")
    with open(path, "wb") as fh:
        fh.write(out.encode("utf-8"))
    return backup


def merge_skill_overrides(entries):
    """Merge {name: state} into ~/.claude/settings.json skillOverrides, with a backup. Never touches other keys."""
    p = os.path.join(claude_dir(), "settings.json")
    cur = read_json_to_edit(p)
    bdir = os.path.join(state_dir(), "backups", time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(bdir, exist_ok=True)
    if os.path.exists(p):
        shutil.copy2(p, os.path.join(bdir, "settings.json"))
    so = cur.get("skillOverrides") if isinstance(cur.get("skillOverrides"), dict) else {}
    so.update(entries)
    cur["skillOverrides"] = so
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(cur, fh, indent=2)
        fh.write("\n")
    return p


# ----------------------------------------------------------------------------- commands

def _catalog(a):
    return scan(getattr(a, "agent", "claude") or "claude", getattr(a, "project", None) or os.getcwd())


def _find(skills, target):
    s = _by_name(skills, target)  # a catalog name wins over a same-named folder in the working directory
    if s:
        return s
    p = target if target.endswith("SKILL.md") else os.path.join(target, "SKILL.md")
    if os.path.isfile(p):
        rp = os.path.realpath(p)
        for s in skills:
            if os.path.realpath(s["path"]) == rp:
                return s
        s = parse_skill(p)
        s.update({"id": s["name"], "plugin": None, "host": "file", "override": "on", "listed": True,
                  "listed_chars": len(s["name"]) + len(s["desc"])})
        skills.append(s)
        return s
    for s in skills:
        if target in (s["id"], s["name"]):
            return s
    return None


def _new_text(a):
    if getattr(a, "desc", None):
        return a.desc.strip()
    if getattr(a, "new", None):
        t = read_text(a.new).strip()
        return re.sub(r"\s+", " ", t)
    raise SystemExit("give --new FILE or --desc TEXT")


def out(obj, as_json, lines):
    if as_json:
        print(json.dumps(obj, indent=2, ensure_ascii=False))
    else:
        print(NL.join(lines))


def cmd_scan(a):
    sk = _catalog(a)
    ls = listed(sk)
    lines = ["%d skills found, %d listed to the model, ~%s tokens of listing (%s)" % (
        len(sk), len(ls), k(est_tokens(sum(s["listed_chars"] for s in ls))), a.agent)]
    for s in sorted(sk, key=lambda s: -s["listed_chars"]):
        flag = "" if s["listed"] else "  [not listed: %s]" % ("disable-model-invocation" if not s["model_invocable"] else s["override"])
        lines.append("  %-44s %5d chars%s" % (s["id"][:44], s["listed_chars"], flag))
    out([{k_: s[k_] for k_ in ("id", "name", "plugin", "host", "path", "listed", "listed_chars", "override")} for s in sk], a.json, lines)
    return 0


def cmd_lint(a):
    sk = _catalog(a)
    cat = listed(sk)
    expanded = []
    for t in a.skills or []:
        if os.path.isdir(t) and not os.path.isfile(os.path.join(t, "SKILL.md")):
            found = sorted(glob.glob(os.path.join(t, "skills", "*", "SKILL.md")) + glob.glob(os.path.join(t, ".claude", "skills", "*", "SKILL.md")))
            expanded += [os.path.dirname(f) for f in found] or [t]
        else:
            expanded.append(t)
    targets = [_find(sk, t) for t in expanded] if a.skills else [s for s in cat if not s["synced"]]
    res, lines, worst = [], [], 0
    for s in targets:
        if s is None:
            continue
        f = lint_skill(s, cat, a.threshold)
        res.append({"id": s["id"], "path": s["path"], "findings": [{"rule": r, "severity": v, "message": m} for r, v, m in f]})
        for r, v, m in f:
            worst = max(worst, SEV[v])
            if SEV[v] >= SEV[a.min]:
                lines.append("%-5s %s %s: %s" % (v.upper(), r, s["id"], m))
    away = 0 if a.skills else len(cat) - len(targets)
    lines.append("%d skills checked; %d findings at %s or above%s" % (
        len(res), len([1 for r in res for x in r["findings"] if SEV[x["severity"]] >= SEV[a.min]]), a.min,
        "; %d synced from claude.ai left out (name one to lint it)" % away if away else ""))
    out(res, a.json, lines)
    return 1 if worst >= 3 else 0


def boundary_clause(sk, a_id, b_id):
    """A starting point for the one boundary sentence research and vendor docs recommend: the other skill's
    first clause as its job. Descriptions usually open with a verb, so 'To <job>, use <name>.' reads."""
    b = next(s for s in sk if s["id"] == b_id)
    first = re.split(r"(?<=[.!?])\s|[:;(,]", b["desc"].strip(), maxsplit=1)[0].strip().rstrip(".")
    words = first.split()
    job = " ".join(words[:9]) + ("..." if len(words) > 9 else "")
    return "To %s%s, use %s." % (job[:1].lower(), job[1:], b["name"])



# harvestwright: 2611.00544 https://arxiv.org/abs/2611.00544 tier A 2026-12-16
# Skill++ found a newly added near-duplicate skill steals routing from the established one, and that
# rewriting the newcomer's description (not the incumbent's) repairs it. conflicts names the newer side.
_BORN = {}


def skill_born(path):
    """(epoch seconds, source) for when a skill first appeared: the first git commit that added its SKILL.md,
    else the file's modification time (installed plugin copies are usually not in git)."""
    if path in _BORN:
        return _BORN[path]
    import subprocess
    res = None
    d = os.path.dirname(os.path.abspath(path))
    try:
        r = subprocess.run(["git", "-C", d, "log", "--diff-filter=A", "--follow", "--format=%ct", "--", os.path.basename(path)],
                           capture_output=True, text=True, timeout=20)
        ts = [int(x) for x in r.stdout.split() if x.isdigit()]
        if r.returncode == 0 and ts:
            res = (ts[-1], "git")
    except (OSError, subprocess.SubprocessError):
        pass
    if res is None:
        try:
            res = (int(os.path.getmtime(path)), "mtime")
        except OSError:
            res = (0, "unknown")
    _BORN[path] = res
    return res


def name_head(name):
    return re.split(r"[-_:.\s]", (name or "").lower(), maxsplit=1)[0]


def name_head_notes(sk):
    """Skills in different plugins whose names share a first word (inside one plugin the shared prefix is deliberate)."""
    by = {}
    for s in sk:
        h = name_head(s["name"])
        if len(h) >= 3:
            by.setdefault(h, []).append(s)
    notes = []
    for h, group in sorted(by.items()):
        if len({s.get("plugin") or "" for s in group}) > 1:
            notes.append({"head": h, "skills": sorted(s["id"] for s in group)})
    return notes


def cmd_conflicts(a):
    sk = listed(_catalog(a))
    ps = pairs(sk, a.threshold)
    lines = ["%d pairs at TF-IDF cosine >= %.2f among %d listed skills (0.65+ near-duplicate)" % (len(ps), a.threshold, len(sk))]
    for p in ps:
        da = next(s for s in sk if s["id"] == p["a"])["desc"]
        db = next(s for s in sk if s["id"] == p["b"])["desc"]
        shared_trig = sorted(set(t.lower() for t in triggers(da)) & set(t.lower() for t in triggers(db)))
        p["shared_triggers"] = shared_trig
        sa, sb = (next(s for s in sk if s["id"] == p[x]) for x in "ab")
        p["suggest_a"] = None if sa["synced"] else boundary_clause(sk, p["a"], p["b"])
        p["suggest_b"] = None if sb["synced"] else boundary_clause(sk, p["b"], p["a"])
        # A synced copy's file time is the last sync, so it cannot say which skill is newer.
        ba, bb = ((0, "synced") if s["synced"] else skill_born(s["path"]) for s in (sa, sb))
        # A commit date and a file time are not comparable (a fresh install of an old skill looks new).
        p["newer"] = None if ba[0] == bb[0] or ba[1] != bb[1] else (p["a"] if ba[0] > bb[0] else p["b"])
        p["newer_by"] = ba[1] if ba[1] == bb[1] else "%s/%s" % (ba[1], bb[1])
        lines.append("%.2f %s ~ %s%s" % (p["score"], p["a"], p["b"], "  NEAR-DUPLICATE" if p["score"] >= 0.65 else ""))
        if p["newer"]:
            lines.append("     newer: %s (by %s); rewrite its description, keep the older one stable" % (p["newer"], p["newer_by"]))
        lines.append("     shared words: %s" % ", ".join(p["shared_terms"]))
        if shared_trig:
            lines.append("     same trigger phrase in both: %s" % "; ".join(shared_trig))
        for s, clause in ((sa, p["suggest_a"]), (sb, p["suggest_b"])):
            lines.append("     boundary for %s: %s" % (s["id"], clause) if clause else
                         "     %s is synced from claude.ai: reword it there, or %s" % (s["id"], synced_off(s)))
    heads = name_head_notes(sk)
    for n in heads:
        lines.append("note: names share the first word '%s' across plugins: %s" % (n["head"], ", ".join(n["skills"])))
    out({"pairs": ps, "name_heads": heads} if a.heads else ps, a.json, lines)
    return 0


def cmd_together(a):
    """Skills loaded into one context (arXiv 2610.25064): descriptions cannot show that two of them write the same file."""
    found, n = loaded_together(a.days, a.project or os.getcwd())
    rows = [{"a": x, "b": y, "contexts": c} for (x, y), c in sorted(found.items(), key=lambda r: (-r[1], r[0])) if c >= a.min]
    lines = ["%d pairs of skills were in one context at least %d times in %d days (%d contexts read)" % (len(rows), a.min, a.days, n)]
    if not rows:
        lines = ["no two skills of different plugins were in one context %d times in %d days (%d contexts read)" % (a.min, a.days, n)]
    lines += ["%4d  %s + %s" % (r["contexts"], r["a"], r["b"]) for r in rows[:30]]
    if len(rows) > 30:
        lines.append("      and %d more; --min N shortens the list, --json has all" % (len(rows) - 30))
    if rows:
        lines.append("do two of them say how to write the same file or message? One takes over and the other's rules are dropped: "
                     "see 'Two skills that write the same thing' in references/rules.md")
    out({"days": a.days, "contexts": n, "together": rows}, a.json, lines)
    return 0


# Routing stability (arXiv 2607.09197): a router is only meaningful if a reworded request still lands on the same
# skill. The overlap scorer mirrors evergreen's trigger_score (share of prompt words found in the description).
ROUTE_STOP = frozenset("a an and are as at be but by can do does for from had has have how i if in into is it its of "
                       "on or so than that the then there these this those to was were what when where which while who "
                       "why will with not no".split())
ROUTE_CODE_RE = re.compile(r"[a-z0-9]+(?:[._:/\\-][a-z0-9]+)+")


def route_stem(w, min_stem=3):
    if len(w) <= min_stem or not w.isalpha():
        return w
    if w.endswith("ies") and len(w) - 3 >= min_stem - 1:
        w = w[:-3] + "y"
    elif w.endswith("es") and w[:-2].endswith(("s", "x", "z", "ch", "sh")) and len(w) - 2 >= min_stem:
        w = w[:-2]
    elif w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    if w.endswith("ied") and len(w) - 3 >= min_stem - 1:
        w = w[:-3] + "y"
    else:
        for suf in ("ing", "ed"):
            if w.endswith(suf) and len(w) - len(suf) >= min_stem:
                w = w[:-len(suf)]
                if len(w) > min_stem and w[-1] == w[-2] and w[-1] not in "lsz":
                    w = w[:-1]
                break
    return w[:-1] if len(w) > min_stem and w.endswith("e") else w


def route_words(text):
    low = text.lower()
    toks = ROUTE_CODE_RE.findall(low)
    toks += [route_stem(w) for w in re.findall(r"[a-z0-9]+", low) if len(w) > 1 and w not in ROUTE_STOP]
    return set(toks)


def route_ranker(descs, scorer="overlap"):
    """descs: {name: description}. Returns rank(prompt) -> [(score, name), ...] best first."""
    words = {n: route_words(d) for n, d in descs.items()}
    df = {}
    for ws in words.values():
        for w in ws:
            df[w] = df.get(w, 0) + 1
    n = len(words)

    def weight(w):
        return math.log((n + 1.0) / (df.get(w, 0) + 1.0)) + 1.0 if scorer == "idf" else 1.0

    def rank(prompt):
        p = route_words(prompt)
        total = sum(weight(w) for w in p) or 1.0
        return sorted(((sum(weight(w) for w in p & ws) / total, name) for name, ws in words.items()), reverse=True)
    return rank


def _route_top(ranked):
    """(name, score, status): status 'ok', 'tie' (top score shared) or 'none' (every score 0, no route)."""
    if not ranked or ranked[0][0] <= 0:
        return None, 0.0, "none"
    if len(ranked) > 1 and ranked[0][0] == ranked[1][0]:
        return None, ranked[0][0], "tie"
    return ranked[0][1], ranked[0][0], "ok"


def stability(descs, pairs_, scorer="overlap"):
    """Ties and zero-overlap results never count as correct or stable. Pairs naming a skill outside descs are
    skipped (listed in 'skipped'); a pair missing a field raises ValueError naming it."""
    for i, pr in enumerate(pairs_):
        miss = [k for k in ("skill", "original", "paraphrase") if not isinstance(pr, dict) or not pr.get(k)]
        if miss:
            raise ValueError("pair %d %s is missing %s" % (i + 1, json.dumps(pr, ensure_ascii=False)[:80], ", ".join(miss)))
    rank = route_ranker(descs, scorer)
    rows, skipped = [], []
    for pr in pairs_:
        if pr["skill"] not in descs:
            skipped.append(pr["skill"])
            continue
        no, so, sto = _route_top(rank(pr["original"]))
        np_, sp_, stp = _route_top(rank(pr["paraphrase"]))
        both = sto == "ok" and stp == "ok"
        status = "STABLE" if both and no == np_ else "UNSTABLE" if both else (
            "TIE" if "tie" in (sto, stp) else "NO-ROUTE")
        rows.append({"skill": pr["skill"], "orig_top": no, "orig_score": round(so, 3), "orig_status": sto,
                     "para_top": np_, "para_score": round(sp_, 3), "para_status": stp, "status": status,
                     "stable": status == "STABLE", "correct_orig": no == pr["skill"], "correct_para": np_ == pr["skill"],
                     "tie": "tie" in (sto, stp), "no_route": "none" in (sto, stp)})
    tot = {k: sum(r[k] for r in rows) for k in ("stable", "correct_orig", "correct_para", "tie", "no_route")}
    tot.update(pairs=len(rows), skills=len(descs), scorer=scorer, skipped=len(skipped))
    return {"summary": tot, "rows": rows, "skipped": skipped}


def cmd_stability(a):
    try:
        with open(a.stability, "r", encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        print("cannot read %s: %s" % (a.stability, e))
        return 2
    except ValueError as e:
        print("bad JSON in %s: %s" % (a.stability, e))
        return 2
    if not isinstance(data, dict) or not data.get("pairs"):
        print("no pairs in %s (want pairs: [{skill, original, paraphrase}] and optional skills: {name: description})" % a.stability)
        return 2
    descs = data.get("skills") or {s["name"]: s["desc"] for s in listed(_catalog(a))}
    try:
        res = stability(descs, data["pairs"], a.scorer)
    except ValueError as e:
        print("error in %s: %s" % (a.stability, e))
        return 2
    t = res["summary"]
    lines = ["warning: skipped pair for %s (not in the catalog)" % n for n in res["skipped"]]
    lines += ["%-8s %-22s orig->%s  para->%s" % (r["status"], r["skill"], r["orig_top"] or r["orig_status"].upper(),
                                                r["para_top"] or r["para_status"].upper()) for r in res["rows"]]
    lines.append("%d skills, %d pairs, scorer %s: stable %d/%d; correct original %d/%d; correct paraphrase %d/%d; ties %d; no route %d; skipped %d"
                 % (t["skills"], t["pairs"], t["scorer"], t["stable"], t["pairs"], t["correct_orig"], t["pairs"],
                    t["correct_para"], t["pairs"], t["tie"], t["no_route"], t["skipped"]))
    out(res, a.json, lines)
    return 0


def cmd_triggers(a):
    sk = _catalog(a)
    s = _find(sk, a.skill)
    if not s:
        print("no skill %s" % a.skill)
        return 2
    t = triggers(s["desc"] + " " + s["when_to_use"])
    terms = key_terms(s["desc"] + " " + s["when_to_use"])
    out({"triggers": t, "key_terms": terms}, a.json, ["triggers (%d):" % len(t)] + ["  " + x for x in t] + ["key terms: " + ", ".join(terms)])
    return 0


def check_rewrite(sk, s, new, threshold=0.45):
    trial = dict(s)
    trial["desc"] = new
    findings = lint_skill(trial, [dict(x, desc=new) if x["id"] == s["id"] else x for x in listed(sk)], threshold)
    lost, dropped = coverage(s["desc"] + " " + s["when_to_use"], new + " " + s["when_to_use"])
    before = max_similarity(listed(sk), s["id"])
    after = max_similarity(listed(sk), s["id"], {s["id"]: new + " " + s["when_to_use"]})
    findings = [f for f in findings if f[0] not in BODY_RULES]
    sim_ok = after[0] < threshold or after[0] <= before[0]
    return {"findings": [{"rule": r, "severity": v, "message": m} for r, v, m in findings], "lost_triggers": lost,
            "dropped_terms": dropped, "chars_before": len(s["desc"]), "chars_after": len(new),
            "max_similarity_before": {"score": before[0], "with": before[1]},
            "max_similarity_after": {"score": after[0], "with": after[1]},
            "similarity_ok": sim_ok,
            "ok": not any(v == "error" for _, v, _ in findings) and not lost and sim_ok}


def cmd_check(a):
    sk = _catalog(a)
    s = _find(sk, a.skill)
    if not s:
        print("no skill %s" % a.skill)
        return 2
    r = check_rewrite(sk, s, _new_text(a), a.threshold)
    lines = ["%s: %d -> %d chars; closest skill %.2f (%s) -> %.2f (%s)" % (
        s["id"], r["chars_before"], r["chars_after"], r["max_similarity_before"]["score"], r["max_similarity_before"]["with"],
        r["max_similarity_after"]["score"], r["max_similarity_after"]["with"])]
    for x in r["findings"]:
        lines.append("  %-5s %s %s" % (x["severity"].upper(), x["rule"], x["message"]))
    for x in r["lost_triggers"]:
        lines.append("  LOST  trigger '%s' (missing words: %s)" % (x["trigger"], ", ".join(x["missing_words"])))
    if r["dropped_terms"]:
        lines.append("  note  frequent terms no longer present: %s" % ", ".join(r["dropped_terms"]))
    if not r["similarity_ok"]:
        lines.append("  SIM   the closest skill is now at or above %.2f and higher than before" % a.threshold)
    lines.append("OK: safe to apply" if r["ok"] else "NOT OK: fix the errors, lost triggers or similarity first (or apply --force)")
    out(r, a.json, lines)
    return 0 if r["ok"] else 1


def cmd_apply(a):
    sk = _catalog(a)
    s = _find(sk, a.skill)
    if not s:
        print("no skill %s" % a.skill)
        return 2
    new = _new_text(a)
    r = check_rewrite(sk, s, new, a.threshold)
    if not r["ok"] and not a.force:
        print("refused: the check found errors or lost triggers; run `check` to see them, or pass --force")
        return 1
    if managed_copy(s["path"]):
        print("refused: %s %s" % (s["path"], managed_copy(s["path"])))
        return 1
    b = set_description(s["path"], new)
    print("wrote %s (backup %s); closest skill now %.2f (%s)" % (s["path"], b, r["max_similarity_after"]["score"], r["max_similarity_after"]["with"]))
    return 0


def cmd_sections(a):
    sk = _catalog(a)
    s = _find(sk, a.skill)
    if not s:
        print("no skill %s" % a.skill)
        return 2
    _, body = body_of(s["path"])
    secs = sections(body)
    cands = {c["heading"] for c in offload_candidates(s["path"], a.min_tokens)}
    nested, no_toc = reference_problems(os.path.dirname(os.path.abspath(s["path"])))
    total = est_tokens(len(NL.join(body)))
    lines = ["%s: body %d lines, ~%s tokens loaded on every use" % (s["id"], len(body), k(total))]
    for x in secs:
        mark = "  -> move to references/%s.md" % slug(x["heading"]) if x["heading"] in cands else ""
        lines.append("  %s%-40s %5d lines ~%6s  %-13s %s%s" % ("  " * (x["level"] - 2), x["heading"][:40], x["lines"], k(x["tokens"]), x["kind"], ", ".join(x["why"]), mark))
    saved = sum(x["tokens"] for x in secs if x["heading"] in cands)
    if cands:
        lines.append("moving the %d marked section(s) keeps ~%s tokens out of every use; each leaves one 'Read <file> when <condition>.' line" % (len(cands), k(saved)))
        lines.append("then: tidy.py split %s --section \"<heading>\" --to references/<file>.md --when \"<the tasks that need it>\"" % s["path"].replace("\\", "/"))
    if nested:
        lines.append("nested references (keep one level deep): " + ", ".join(nested))
    if no_toc:
        lines.append("add a contents list to: " + ", ".join(no_toc))
    out({"id": s["id"], "body_tokens": total, "sections": secs, "offload": sorted(cands), "offload_tokens": saved,
         "nested": nested, "no_toc": no_toc}, a.json, lines)
    return 0


def cmd_split(a):
    sk = _catalog(a)
    s = _find(sk, a.skill)
    if not s:
        print("no skill %s" % a.skill)
        return 2
    if managed_copy(s["path"]):
        print("refused: %s %s" % (s["path"], managed_copy(s["path"])))
        return 1
    if not a.when or len(a.when.split()) < 3:
        print("refused: --when must say which tasks need this section (at least three words), so the agent knows when to read it")
        return 1
    to = a.to or "references/%s.md" % slug(a.section)
    try:
        target, backup = split_section(s["path"], a.section, to, a.when)
    except ValueError as e:
        print("refused: %s" % e)
        return 1
    _, body = body_of(s["path"])
    print("moved '%s' to %s; SKILL.md body now ~%s tokens (backup %s)" % (a.section, target, k(est_tokens(len(NL.join(body)))), backup))
    return 0


def cmd_budget(a):
    sk = _catalog(a)
    b = budgets(sk, a.window)
    lines = ["%d skills listed, %s chars (~%s tokens) of listing, window %s" % (b["skills_listed"], k(b["listing_chars"]), k(b["listing_tokens_est"]), k(a.window)),
             "claude: budget %s chars (%s) -> %s (%s)" % (k(b["claude"]["budget_chars"]), b["claude"]["budget_source"], "OVER" if b["claude"]["over"] else "within", b["claude"]["rule"]),
             "codex:  %s of %s %s -> %s (%s)" % (k(b["codex"]["used"]), k(b["codex"]["budget"]), b["codex"]["unit"], "OVER" if b["codex"]["over"] else "within", b["codex"]["rule"])]
    if b["claude"]["cut_1536"]:
        lines.append("cut at 1,536 in Claude Code: " + ", ".join(b["claude"]["cut_1536"]))
    if b["spec"]["over_1024"]:
        lines.append("over the spec's 1,024: " + ", ".join(b["spec"]["over_1024"]))
    sent = b["sent"] = sent_listing(a.project) if a.agent in ("claude", "all") else None
    if sent:
        lines.append("sent to the newest session here (%s, Claude Code %s%s): %d skills, %s chars (~%s tokens)" % (
            sent["date"], sent["version"], "" if sent["same_folder"] else ", started in " + sent["folder"],
            sent["skills"], k(sent["chars"]), k(est_tokens(sent["chars"]))))
        if sent["bundled"]:
            lines.append("  %d come with Claude Code, %s chars: %s" % (len(sent["bundled"]), k(sum(sent["bundled"].values())),
                                                                       ", ".join("%s %s" % (n, k(c)) for n, c in list(sent["bundled"].items())[:5])))
        if sent["served"]:
            lines.append("  %d come from MCP servers, %s chars: %s" % (len(sent["served"]), k(sent["served_chars"]), ", ".join(sent["served"][:5])))
        if sent["name_only"]:
            lines.append("  %d are listed by name only (over the budget, or set so): %s" % (len(sent["name_only"]), ", ".join(sent["name_only"][:8])))
    out(b, a.json, lines)
    return 0


def cmd_usage(a):
    c = usage(a.days)
    h = usage(a.days, headless=True)
    sk = listed(_catalog(a))
    rows = [(s["id"], c.get(s["name"], 0), s["listed_chars"], h.get(s["name"], 0)) for s in sk]
    rows.sort(key=lambda r: (r[1], -r[2]))
    lines = ["skill invocations in the last %d days (Claude Code Skill calls and slash commands, Codex skill blocks; "
             "headless eval and script runs shown apart, never as use)" % a.days]
    for sid, n, ch, hn in rows:
        lines.append("  %4d  %-44s %5d chars listed%s" % (n, sid[:44], ch, "  (+%d headless)" % hn if hn else ""))
    unused = [r for r in rows if r[1] == 0]
    lines.append("%d of %d listed skills unused; their descriptions cost ~%s tokens every session" % (
        len(unused), len(rows), k(est_tokens(sum(r[2] for r in unused)))))
    out({"days": a.days, "counts": {r[0]: r[1] for r in rows}, "headless": {r[0]: r[3] for r in rows if r[3]}},
        a.json, lines)
    return 0


def cmd_offload(a):
    c = usage(a.days)
    sk = listed(_catalog(a))
    unused = [s for s in sk if c.get(s["name"], 0) == 0]
    user_level = [s for s in unused if not s["plugin"]]
    plugin_level = [s for s in unused if s["plugin"] and not s["synced"]]
    used = {s["plugin"] for s in sk if s["synced"] and c.get(s["name"], 0)}
    away = {"enabledPlugins": {s["plugin"] + "@synced": False for s in unused if s["synced"] and s["plugin"] not in used | {"anthropic-skills"}},
            "skillOverrides": {s["id"]: "off" for s in unused if s["plugin"] == "anthropic-skills"}}
    save = sum(len(s["desc"]) + len(s["when_to_use"]) for s in user_level)
    entries = dict((s["name"], "name-only") for s in user_level)
    lines = ["unused for %d days: %d skills. name-only keeps them invocable by name and saves ~%s tokens a session." % (
        a.days, len(unused), k(est_tokens(save)))]
    if entries:
        lines.append("Claude Code (~/.claude/settings.json):")
        lines.append(json.dumps({"skillOverrides": entries}, indent=2))
    if plugin_level:
        by = {}
        for s in plugin_level:
            by.setdefault(s["plugin"], []).append(s["name"])
        lines.append("plugin skills are not affected by skillOverrides; disable the plugin per project in /plugin (enabledPlugins) if none of its skills is used:")
        for p, names in sorted(by.items()):
            lines.append("  %s: unused %s" % (p, ", ".join(names)))
    if away["enabledPlugins"] or away["skillOverrides"]:
        lines.append("synced from claude.ai and unused: turn them off there, or merge what you agree to into ~/.claude/settings.json by hand:")
        lines.append(json.dumps(away))
    sent = sent_listing(a.project)
    idle = {n: ch for n, ch in (sent or {}).get("bundled", {}).items() if not c.get(n) and n not in sent["name_only"]}
    if idle:
        lines.append("come with Claude Code and unused, %s chars a session: merge what you agree to by hand (Claude can still run them by name), or set disableBundledSkills to turn all off:" % k(sum(idle.values())))
        lines.append(json.dumps({"skillOverrides": dict((n, "name-only") for n in idle)}))
    lines.append("Codex (~/.codex/config.toml), for the same skills if Codex loads them:")
    for s in user_level:
        lines.append('  [[skills.config]]' + NL + '  path = "%s"' % s["path"].replace("\\", "/") + NL + "  enabled = false")
    if a.write and entries:
        try:
            p = merge_skill_overrides(entries)
        except ValueError as ex:
            print("refused: %s" % ex)
            return 1
        lines.append("wrote skillOverrides into %s (backup under %s)" % (p, os.path.join(state_dir(), "backups")))
    elif entries:
        lines.append("dry run; pass --write to merge the Claude Code entries (a backup is kept)")
    out({"unused": [s["id"] for s in unused], "skillOverrides": entries, "synced": away, "save_tokens_est": est_tokens(save)}, a.json, lines)
    return 0


# ----------------------------------------------------------------------------- rule reasons (arXiv 2608.11095)

RULE_BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*\S)")
RULE_WORD_RE = re.compile(r"(?i)\b(?:never|always|must|do not|don't|should|only)\b")
REASON_RE = re.compile(
    r"(?i)(?:\bsince \d{4}-\d{2}|\(arxiv|\barxiv \d{4}\.|\b[LRCT]-\d|\bwhy:|\bbecause\b|\breason:|\bso that\b"
    r"|\botherwise\b|\bchecked \d{4}-\d{2}|\(\d{4}-\d{2}-\d{2}\b|\bto (?:avoid|prevent|save|keep)\b|, so\b"
    r"|\bor (?:else|it|the \w+) (?:is|are|fails?|breaks?)\b|\([^)]*\b(?:cannot|can't|refuses?|fails?)\b[^)]*\)|\bthis is a\b)")


def rule_lines(text):
    """Rules of an instruction file: whole bullets (continuation lines joined) and imperative paragraphs,
    outside code fences (``` or ~~~) and headings. Each rule is scored on its joined text."""
    items, fence, cur = [], None, None
    for i, ln in enumerate(text.splitlines(), 1):
        st = ln.strip()
        if fence:
            if st.startswith(fence):
                fence = None
            continue
        if st.startswith(("```", "~~~")):
            fence, cur = st[:3], None
            continue
        if not st or st.startswith(("#", "@", "|", ">", "<!--")):
            cur = None
            continue
        m = RULE_BULLET_RE.match(ln)
        if m:
            cur = {"line": i, "text": m.group(1), "bullet": True}
            items.append(cur)
        elif cur is not None:  # wrapped or indented continuation of the item above
            cur["text"] += " " + st
        else:
            cur = {"line": i, "text": st, "bullet": False}
            items.append(cur)
    rules = []
    for it in items:
        body = it["text"]
        if (it["bullet"] or RULE_WORD_RE.search(body)) and len(body.split()) >= 4:  # a bare link or label is no rule
            rules.append({"line": it["line"], "text": body, "reason": bool(REASON_RE.search(body))})
    return rules


def _blame_times(path):
    """{line: unix time} from git blame, empty outside git."""
    import subprocess
    try:
        r = subprocess.run(["git", "-C", os.path.dirname(os.path.abspath(path)), "blame", "--line-porcelain", "--", os.path.basename(path)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return {}
    if r.returncode:
        return {}
    times, cur = {}, None
    for ln in r.stdout.splitlines():
        parts = ln.split(" ")
        if len(parts) >= 3 and re.fullmatch(r"[0-9a-f]{40}", parts[0]):
            cur = int(parts[2])
        elif ln.startswith("committer-time ") and cur:
            times[cur] = int(parts[1])
    return times


def rule_reasons(chain):
    res = []
    for x in chain:
        if "auto-memory" in str(x.get("via")):
            continue
        rules = rule_lines(read_text(x["path"]))
        bare = [r for r in rules if not r["reason"]]
        times = _blame_times(x["path"]) if bare else {}
        for r in bare:
            r["time"] = times.get(r["line"])
        bare.sort(key=lambda r: (r["time"] is None, r["time"] or 0, r["line"]))
        res.append({"path": x["path"], "rules": len(rules), "with_reason": len(rules) - len(bare), "reasonless": bare})
    return res


def cmd_startup(a):
    project = a.project or os.getcwd()
    chain = instruction_chain(project)
    mcp = mcp_settings(project)
    sk = listed(scan("claude", project))
    total = sum(x["tokens_est"] for x in chain)
    lines = ["always-loaded instructions: ~%s tokens in %d files" % (k(total), len(chain))]
    for x in sorted(chain, key=lambda x: -x["chars"]):
        lines.append("  ~%6s  %s%s" % (k(x["tokens_est"]), x["path"], ("  (via %s)" % x["via"]) if x["via"] else ""))
    lines.append("skill listing: ~%s tokens for %d skills (see `budget`, `usage`, `offload`)" % (
        k(est_tokens(sum(s["listed_chars"] for s in sk))), len(sk)))
    lines.append("MCP: %d servers; alwaysLoad (schemas loaded upfront): %s; ENABLE_TOOL_SEARCH=%s" % (
        len(mcp["servers"]), ", ".join(mcp["always_load"]) or "none", mcp["enable_tool_search"] or "default (on)"))
    if str(mcp["enable_tool_search"]).lower() == "false":
        lines.append("  tool search is off: every MCP tool schema loads at startup; unset it to defer them")
    res = {"instructions": chain, "mcp": mcp, "skills_listed": len(sk)}
    if getattr(a, "reasons", False):
        rr = rule_reasons(chain)
        res["reasons"] = rr
        n, w = sum(r["rules"] for r in rr), sum(r["with_reason"] for r in rr)
        lines.append("rule reasons: %d of %d rules carry a reason; reasonless rules are hard to delete safely later" % (w, n))
        for r in rr:
            lines.append("  %3d/%-3d  %s" % (r["with_reason"], r["rules"], r["path"]))
            for b in r["reasonless"][:20]:
                when = _dt.datetime.fromtimestamp(b["time"]).strftime("%Y-%m-%d") if b["time"] else "untracked"
                lines.append("      L%-4d %s  %s" % (b["line"], when, b["text"][:90]))
            if len(r["reasonless"]) > 20:
                lines.append("      ... %d more (--json for all)" % (len(r["reasonless"]) - 20))
    out(res, a.json, lines)
    return 0


def cmd_harvest(a):
    sk = listed(_catalog(a))
    s = _find(sk, a.name)
    if not s:
        print("no skill %s" % a.name)
        return 2
    trig = [t.lower() for t in triggers(s["desc"])]
    drop = _name_words(sk)
    mine = set(key_terms(s["desc"], 15)) - drop
    sessions = {}
    for sid, kind, name, text in claude_events(a.days):
        sessions.setdefault(sid, []).append((kind, name, text))
    missed, doubtful = [], []
    for sid, evs in sessions.items():
        for i, (kind, name, text) in enumerate(evs):
            if kind == "prompt":
                low = text.lower()
                hit = any(t in low for t in trig) or len(mine & set(tokens(low))) >= 3
                after = evs[i + 1:i + 6]
                used = any(k_ in ("skill", "command") and n.split(":")[-1] == s["name"] for k_, n, _ in after)
                if hit and not used:
                    missed.append(text[:240])
            elif kind == "skill" and name.split(":")[-1] == s["name"]:
                prev = next((t for k_, _, t in reversed(evs[:i]) if k_ == "prompt"), "")
                if prev and not (mine & set(tokens(prev.lower()))):
                    doubtful.append(prev[:240])
    near = pairs(sk, 0.3)
    sib = [p["b"] if p["a"] == s["id"] else p["a"] for p in near if s["id"] in (p["a"], p["b"])][:3]
    brief = [
        "# One-rewrite brief: %s" % s["id"], "",
        "Rewrite the description once (arXiv 2606.30775: one rewrite fed with false-positive and false-negative cases",
        "captures most of the gain; editing both sides of a confused pair adds under 0.5%). Rules: key use case first,",
        "what it does plus 'Use when', third person or imperative, at most 1,024 chars (about 100-200 words), no steering",
        "text, one short 'Not for X (that is Y)' boundary at the end if a sibling below is close. Keep every trigger's",
        "meaning. Then run: tidy.py check %s --new <file>" % s["path"], "",
        "## Current description (%d chars)" % len(s["desc"]), "", s["desc"], "",
        "## Closest skills", ""] + ["- %s: %s" % (x, next(y for y in sk if y["id"] == x)["desc"][:300]) for x in sib] + [
        "", "## Prompts that matched its triggers but did not invoke it (%d, heuristic)" % len(missed), ""] + [
        "- " + m.replace(NL, " ") for m in missed[:5]] + [
        "", "## Invocations whose prompt shares none of its key terms (%d, heuristic)" % len(doubtful), ""] + [
        "- " + m.replace(NL, " ") for m in doubtful[:5]]
    d = os.path.join(state_dir(), "briefs")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "%s.md" % s["name"])
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(NL.join(brief) + NL)
    print("brief written to %s (%d missed, %d doubtful, %d close skills)" % (p, len(missed), len(doubtful), len(sib)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="tidy.py", description="Keep an agent's skill catalog cheap and unambiguous.")
    sp = ap.add_subparsers(dest="cmd")

    def common(p, agent=True):
        if agent:
            p.add_argument("--agent", default="claude", choices=AGENTS)
            p.add_argument("--project", help="project root (default: cwd)")
        p.add_argument("--json", action="store_true")
        p.add_argument("--threshold", type=float, default=0.45, help="similarity that counts as possibly confusable")
        return p

    common(sp.add_parser("scan", help="the catalog the agent loads")).set_defaults(fn=cmd_scan)
    p = common(sp.add_parser("lint", help="rule check of descriptions"))
    p.add_argument("skills", nargs="*")
    p.add_argument("--min", default="warn", choices=["info", "warn", "error"])
    p.set_defaults(fn=cmd_lint)
    pc = common(sp.add_parser("conflicts", help="similar pairs with shared words, the newer side and a boundary clause"))
    pc.add_argument("--heads", action="store_true", help="with --json, return {pairs, name_heads}")
    pc.add_argument("--stability", metavar="PAIRS_JSON", help="route each original and paraphrased prompt; report stable, correct, ties")
    pc.add_argument("--scorer", default="overlap", choices=["overlap", "idf"], help="with --stability: word share, or IDF-weighted share")
    pc.add_argument("--together", action="store_true", help="skills of different plugins that were loaded into one context, from Claude Code transcripts")
    pc.add_argument("--days", type=int, default=30, help="with --together: how far back")
    pc.add_argument("--min", type=int, default=2, help="with --together: contexts a pair must share")
    pc.set_defaults(fn=lambda a: cmd_stability(a) if a.stability else cmd_together(a) if a.together else cmd_conflicts(a))
    p = common(sp.add_parser("triggers", help="trigger phrases and key terms of one skill"))
    p.add_argument("skill")
    p.set_defaults(fn=cmd_triggers)
    for name, fn, h in (("check", cmd_check, "check a proposed description"), ("apply", cmd_apply, "write a checked description")):
        p = common(sp.add_parser(name, help=h))
        p.add_argument("skill")
        p.add_argument("--new", help="file holding the new description")
        p.add_argument("--desc", help="the new description text")
        if name == "apply":
            p.add_argument("--force", action="store_true")
        p.set_defaults(fn=fn)
    p = common(sp.add_parser("sections", help="body sections by size and kind; what could load on demand"))
    p.add_argument("skill")
    p.add_argument("--min-tokens", type=int, default=250)
    p.set_defaults(fn=cmd_sections)
    p = common(sp.add_parser("split", help="move one body section to a reference file read only when needed"))
    p.add_argument("skill")
    p.add_argument("--section", required=True, help="the heading text of the section to move")
    p.add_argument("--to", help="relative target (default references/<heading-slug>.md)")
    p.add_argument("--when", help="which tasks need it: becomes 'Read <file> when <this>.'")
    p.set_defaults(fn=cmd_split)
    p = common(sp.add_parser("park", help="move a skill to the parking lot: unlisted, still findable through the index"))
    p.add_argument("name", nargs="?")
    p.add_argument("--scope", default="user", choices=["user", "project"])
    p.add_argument("--group", help="index group (default: the name's first word)")
    p.add_argument("--line", help="the index line (default: the description's 'Use when' clause)")
    p.add_argument("--soft", action="store_true", help="Claude Code only: skillOverrides off, folder stays")
    p.add_argument("--plugin", help="disable this Claude Code plugin and index its skills")
    p.add_argument("--yes", action="store_true", help="with --plugin: the user agreed that its hooks, servers, agents, commands and output styles stop too")
    p.set_defaults(fn=cmd_park)
    p = common(sp.add_parser("unpark", help="put a parked skill back where it was"))
    p.add_argument("name")
    p.add_argument("--scope", default="user", choices=["user", "project"])
    p.set_defaults(fn=cmd_unpark)
    p = common(sp.add_parser("parked", help="the parking lot: list | index | doctor | suggest | alias NAME PATH | forget NAME | find TASK"))
    p.add_argument("action", nargs="?", default="list", choices=["list", "index", "doctor", "suggest", "alias", "forget", "find"])
    p.add_argument("args", nargs="*", help="alias: NAME PATH, a link unpark should recreate; find: task words")
    p.add_argument("--top", type=int, default=3, help="find: lines to print")
    p.add_argument("--scope", default="user", choices=["user", "project"])
    p.add_argument("--days", type=int, default=30)
    p.set_defaults(fn=cmd_parked)
    p = common(sp.add_parser("budget", help="listing size against each host's budget"))
    p.add_argument("--window", type=int, default=200000, help="model context window in tokens (default 200000)")
    p.set_defaults(fn=cmd_budget)
    p = common(sp.add_parser("usage", help="invocations per skill from transcripts"))
    p.add_argument("--days", type=int, default=30)
    p.set_defaults(fn=cmd_usage)
    p = common(sp.add_parser("offload", help="never-used skills to name-only / off"))
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--write", action="store_true")
    p.set_defaults(fn=cmd_offload)
    p = common(sp.add_parser("startup", help="always-loaded instructions, memory and MCP settings"))
    p.add_argument("--reasons", action="store_true",
                   help="count rule lines carrying a reason (Since date, arXiv, L-/R- id, because, why:) and list the reasonless, oldest first")
    p.set_defaults(fn=cmd_startup)
    p = common(sp.add_parser("harvest", help="missed and doubtful invocations as a rewrite brief"))
    p.add_argument("name")
    p.add_argument("--days", type=int, default=60)
    p.set_defaults(fn=cmd_harvest)
    sp.add_parser("version").set_defaults(fn=lambda a: print(VERSION) or 0)
    a = ap.parse_args(argv)
    if not getattr(a, "fn", None):
        ap.print_help()
        return 2
    return a.fn(a)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # a Windows pipe defaults to a code page that lacks many letters of names and paths
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
