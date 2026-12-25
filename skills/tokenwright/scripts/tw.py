#!/usr/bin/env python3
"""tw.py: spend fewer tokens on the same result. Standard library only, Python 3.9+.

Commands
  changed <paths...>      skip a re-read: report which files changed since the last snapshot, print only the diff
  score [transcript]      rank the token sinks in a Claude Code transcript (JSONL) and name the fix;
                          cache hit rate, 1h/5m writes, cache-bust sinks (idea: kitaekatt/plugins-kit cache-kit, MIT)
  repeats <transcripts..> find command sequences repeated across sessions: script candidates
  skill <dir>             token cost of a skill or plugin: what loads always, on trigger, on demand
  outline <files...>      a code file's declarations with first and last line, for a ranged Read
  estimate <paths...>     rough token count of files (chars / 2.3)
  catalog <args...>       the whole skill catalog: forwards to tokenwright-catalog's tidy.py (lint, conflicts, park...)
  hook <pre|post>         hook entry point (reads the hook JSON on stdin); off unless TOKENWRIGHT_HOOKS is set
  note --saved N --why W --how H   record, in the transcript, why and how tokenwright was used and the tokens
                          you think it saved (cost reports such as chainwright read it; prints one word)
  meter [session]         tool output so far in a session, as counted by the hook (for a status line)
  usage [--by day]        roll up every transcript under ~/.claude/projects by day, model, project or
                          session: fresh input, output, cache read/write, estimated list-price dollars,
                          share of calls that reused or rebuilt the prompt cache, tips
                          (idea: github/awesome-copilot chronicle-stats, MIT)
  audit [--last N]        did tokenwright pay: fixed cost, parking saving, runtime use, missed chances
  results [--days N]      tool output per request by model and effort: did it grow, who asked for it, and what
                          a lower inline limit would keep out
  crush [file|-]          triage view of big JSON or log output: head, tail and rare items; full copy saved to disk

Token counts are estimates (about 4 characters per token for English and code). Use them to rank, not to bill.
"""
# harvestwright: kitaekatt-cache-report https://github.com/kitaekatt/plugins-kit/tree/main/plugins/cache-kit tier - 2026-11-28
# harvestwright: alla-headroom https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/advanced_llm_apps/llm_optimization_tools/headroom_context_optimization adopt-partly - 2026-12-03
# harvestwright: paper 2612.02442 https://arxiv.org/abs/2612.02442 tier - 2026-12-16 (quiet read nudge)
# harvestwright: freehand-startup-share https://github.com/microsoft/FreeHand/blob/main/docs/benchmarks.md tier - 2026-12-25
# harvestwright: alla-toon https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/advanced_llm_apps/llm_optimization_tools/toonify_token_optimization adopt-partly - 2026-12-03

import os
import sys

if sys.argv[1:2] == ["hook"] and os.environ.get("TOKENWRIGHT_HOOKS", "").lower() not in ("warn", "block", "1", "on"):
    sys.exit(0)   # off by default: leave before the imports below, so an idle hook costs one bare interpreter start
import argparse
import ast
import errno
import hashlib
import io
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
# harvestwright: ac-chronicle-stats https://github.com/github/awesome-copilot/tree/main/extensions/chronicle-stats tier A 2026-12-03


VERSION = "0.4.46"
CHARS_PER_TOKEN = 2.3        # measured 2026-11-16 on Opus 5.5, Fable 5.2, Sonnet 5 tool output (T-20261116-10)
BIG_FILE_LINES = 400        # a whole read of a file this long, used for a few lines, is a sink
BIG_OUTPUT_CHARS = 20000    # a tool result this long is a sink unless it was the point
POLL_RUNS = 3               # the same shell command run this often is polling
DEBUG_LOOP_ERRORS = 3       # this many failed calls in a row to one tool is a debug loop
SNAP_DIR_DEFAULT = ".tokenwright/snapshots"
SNAP_MAX_BYTES = 2_000_000
IMAGE_TOKENS = 1600         # an image whose size cannot be read is counted as this much
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")
IMAGE_PATCH = 28            # an image costs one token per patch of 28 x 28 pixels
IMAGE_EDGE, IMAGE_CAP = 2576, 4784  # Claude 4.7 and later shrink an image to these limits (older: 1,568 and 1,568)
IMAGE_WARN_TOKENS = 3200    # about 1,580 x 1,580 pixels: above this the pre hook suggests a smaller size
METER_STEP_TOKENS = 43000   # the hook meter speaks once per this many tokens of tool output (~100k chars)
COMPARE_MIN_CALLS = 10      # past sessions shorter than this are not compared


def tokens(n_chars):
    return int(math.ceil(round(n_chars / CHARS_PER_TOKEN, 6)))


class ReaderGone(Exception):
    """The program that read the output (`| head`) has stopped."""


def to_stdout(write, *args):
    try:
        write(*args)
    except OSError as e:
        if e.errno not in (errno.EPIPE, errno.EINVAL):      # Windows calls a closed pipe EINVAL
            raise
        raise ReaderGone() from e


def out(text):
    to_stdout(sys.stdout.write, text.rstrip("\n") + "\n")


# ---------------------------------------------------------------- images

# harvestwright: kevintngo-paper-city-skill https://github.com/kevintngo/paper-city-skill tier - 2026-11-28
def image_size(path):
    """(width, height) read from a PNG, JPEG, GIF, WebP or BMP header, or None when it cannot be parsed."""
    le = lambda b: int.from_bytes(b, "little")
    be = lambda b: int.from_bytes(b, "big")
    try:
        with (io.BytesIO(path) if isinstance(path, (bytes, bytearray)) else open(path, "rb")) as f:
            h = f.read(32)
            if h[:8] == bytes.fromhex("89504e470d0a1a0a") and h[12:16] == b"IHDR":
                w, ht = be(h[16:20]), be(h[20:24])
            elif h[:6] in (b"GIF87a", b"GIF89a"):
                w, ht = le(h[6:8]), le(h[8:10])
            elif h[:2] == b"BM" and len(h) >= 26:
                w, ht = le(h[18:22]), abs(int.from_bytes(h[22:26], "little", signed=True))
            elif h[:4] == b"RIFF" and h[8:12] == b"WEBP" and len(h) >= 30:
                kind = h[12:16]
                if kind == b"VP8 " and h[23:26] == bytes.fromhex("9d012a"):
                    w, ht = le(h[26:28]) & 0x3FFF, le(h[28:30]) & 0x3FFF
                elif kind == b"VP8L" and h[20] == 0x2F:
                    w, ht = (le(h[21:25]) & 0x3FFF) + 1, ((le(h[21:25]) >> 14) & 0x3FFF) + 1
                elif kind == b"VP8X":
                    w, ht = le(h[24:27]) + 1, le(h[27:30]) + 1
                else:
                    return None
            elif h[:2] == bytes.fromhex("ffd8"):
                f.seek(2)
                while True:     # walk the segments to the frame header (SOF), which holds the size
                    b = f.read(1)
                    while b and b[0] != 0xFF:
                        b = f.read(1)
                    while b and b[0] == 0xFF:
                        b = f.read(1)
                    if not b:
                        return None
                    m = b[0]
                    if m in (0x00, 0x01, 0xD8) or 0xD0 <= m <= 0xD7:
                        continue
                    seg = f.read(2)
                    if len(seg) < 2 or m in (0xD9, 0xDA):
                        return None
                    if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                        d = f.read(5)
                        if len(d) < 5:
                            return None
                        w, ht = be(d[3:5]), be(d[1:3])
                        break
                    f.seek(max(be(seg) - 2, 0), 1)
            else:
                return None
    except (OSError, IndexError, ValueError):
        return None
    return (w, ht) if w > 0 and ht > 0 else None


def visual_tokens(w, h, edge=IMAGE_EDGE, cap=IMAGE_CAP):
    """Tokens Claude counts for an image: one per started 28 x 28 pixel patch, after shrinking it to the model's
    limits (https://platform.claude.com/docs/en/build-with-claude/vision, read 2026-12-22). A shrunk image comes
    out at the cap or a few tokens under it."""
    scale = min(1.0, edge / max(w, h))
    return min(cap, math.ceil(w * scale / IMAGE_PATCH) * math.ceil(h * scale / IMAGE_PATCH))


def image_tokens(path):
    """Tokens an image costs by its size, or None when its header cannot be parsed."""
    wh = image_size(path)
    return visual_tokens(*wh) if wh else None


# ---------------------------------------------------------------- media (offload measurement)

AUDIO_VIDEO_EXT = (".mp3", ".wav", ".flac", ".m4a", ".ogg", ".opus", ".mp4", ".mkv", ".webm", ".mov", ".avi")
_SHOT_TOOL = re.compile(r"screenshot|screen_capture|computer|capture_plugin_gui|desk", re.I)
_SHEET = re.compile(r"sheet|contact|grid|montage|compare|side.?by|takes?[_-]", re.I)
_MEDIA_CMD = re.compile(r"whisper|yt-dlp|ffmpeg|ffprobe|tesseract|ocr", re.I)


def _b64_image_tokens(src):
    """Tokens of a base64 image block, by its decoded header; a full-size image when it cannot be parsed."""
    import base64
    data = (src or {}).get("data") or ""
    try:
        wh = image_size(base64.b64decode(data[:400000] + "=" * (-len(data[:400000]) % 4)))
    except ValueError:
        wh = None
    return visual_tokens(*wh) if wh else IMAGE_TOKENS


def _images_in(c):
    """Token cost of every image block inside a content value."""
    if isinstance(c, list):
        return [t for x in c for t in _images_in(x)]
    if isinstance(c, dict):
        if c.get("type") == "image":
            return [_b64_image_tokens(c.get("source"))]
        return _images_in(c.get("content"))
    return []


def media_kind(name, inp):
    """The offload kind a tool call that returned an image or big text would map to."""
    fp = str(inp.get("file_path") or inp.get("path") or "")
    if _SHOT_TOOL.search(name):
        return "screenshot (ocr/caption)"
    if fp and _SHEET.search(Path(fp).name):
        return "contact sheet (rank)"
    if fp:
        return image_intent(fp)
    return "other image (%s)" % name


_RENDER_IMG = re.compile(r"comfyui|/output/|/temp/|/tmp/|scratch|gmod|/out/|render|frame|take|_v\d|shot\d|seed|sprite|logo|banner|art/|mockup|preview", re.I)
_SCREEN_IMG = re.compile(r"screenshot|screen|capture|snap|/ui|page|browser|desk", re.I)


def image_intent(fp):
    """What an image read was for: judging a render (the agent's eye is the point), reading a screen, or other."""
    f = fp.replace(chr(92), "/")
    if f.lower().endswith(".pdf"):
        return "image read, document page (ocr)"
    if _SCREEN_IMG.search(f):
        return "image read, screenshot/UI (ocr/caption)"
    if _RENDER_IMG.search(f):
        return "image read, render/frame (judge; keep)"
    return "image read, other (caption)"


_READING_CMD = re.compile(r"rw\.py|readwright|chapter|\bch\d|\.body\.txt|\.prose\.txt|arxiv|Books", re.I)
_STATE_CMD = re.compile(r"(cat|sed -n|head|Get-Content)[^|;&]*\.md|SKILL\.md|HANDOFF|AGENTS\.md|continue-prompt")


def shell_intent(cmd):
    """Why a big shell output was produced: deliberate reading, start-of-session doc loading, or the rest."""
    if _READING_CMD.search(cmd):
        return "shell output, book/paper reading (needed whole)"
    if _STATE_CMD.search(cmd):
        return "shell output, doc/state load (trim docs)"
    return "shell output (triage)"


def media_scan(path):
    """Counter of offload kind -> [count, tokens] for one transcript: images by origin, audio/video
    handling commands, and big text outputs by tool."""
    uses, agg = {}, defaultdict(lambda: [0, 0])
    big_reads, edited = [], set()
    norm = lambda f: f.replace(chr(92), "/").lower()
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"image"' not in line and '"tool_use"' not in line and '"tool_result"' not in line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            msg = rec.get("message") if isinstance(rec, dict) else None
            content = msg.get("content") if isinstance(msg, dict) else None
            if not isinstance(content, list):
                continue
            for c in content:
                if not isinstance(c, dict):
                    continue
                t = c.get("type")
                if t == "tool_use":
                    inp = c.get("input") if isinstance(c.get("input"), dict) else {}
                    uses[c.get("id")] = (c.get("name", "?"), inp)
                    if c.get("name") in ("Edit", "MultiEdit", "Write", "NotebookEdit") and inp.get("file_path"):
                        edited.add(norm(str(inp["file_path"])))
                    cmd = str(inp.get("command") or "")
                    blob = cmd + " " + str(inp.get("file_path") or "")
                    if _MEDIA_CMD.search(cmd) or blob.lower().rstrip().endswith(AUDIO_VIDEO_EXT) or any(
                            e + " " in blob.lower() or e + '"' in blob.lower() for e in AUDIO_VIDEO_EXT):
                        agg["audio/video command (stt/frames)"][0] += 1
                elif t == "image" and rec.get("type") == "user":
                    agg["pasted image (caption/ocr)"][0] += 1
                    agg["pasted image (caption/ocr)"][1] += _b64_image_tokens(c.get("source"))
                elif t == "tool_result":
                    name, inp = uses.get(c.get("tool_use_id"), ("?", {}))
                    imgs = _images_in(c.get("content"))
                    if imgs:
                        k = media_kind(name, inp)
                        agg[k][0] += len(imgs)
                        agg[k][1] += sum(imgs)
                    else:
                        n = len(_content_text(c.get("content")))
                        if n >= BIG_OUTPUT_CHARS and name == "Read" and inp.get("file_path"):
                            big_reads.append((norm(str(inp["file_path"])), tokens(n)))
                        elif n >= BIG_OUTPUT_CHARS:
                            k = "big text: " + ("web page (summarize)" if "fetch" in name.lower() or "web" in name.lower()
                                                else shell_intent(str(inp.get("command") or "")) if name in ("Bash", "PowerShell")
                                                else "file read (search)" if name == "Read" else "other tool (triage)")
                            agg[k][0] += 1
                            agg[k][1] += tokens(n)
    for f, t in big_reads:
        k = ("big text: file read, later edited (needed whole)" if f in edited
             else "big text: saved tool output re-read (triage)" if "/tool-results/" in f
             else "big text: file read (search)")
        agg[k][0] += 1
        agg[k][1] += t
    return agg


def cmd_media(a):
    """Rank offload kinds across sessions by tokens; aggregates only, no transcript content."""
    import time as _t
    root = Path(a.root) if a.root else Path.home() / ".claude" / "projects"
    cutoff = _t.time() - a.days * 86400
    files = [p for p in root.rglob("*.jsonl") if p.stat().st_mtime >= cutoff]
    total, sessions = defaultdict(lambda: [0, 0, 0]), 0
    for p in files:
        agg = media_scan(p)
        sessions += 1
        for k, (n, t) in agg.items():
            total[k][0] += n
            total[k][1] += t
            total[k][2] += 1
    rows = sorted(total.items(), key=lambda kv: -kv[1][1])
    if a.json:
        out(json.dumps({"days": a.days, "transcripts": sessions,
                        "kinds": [{"kind": k, "count": n, "tokens": t, "transcripts": s} for k, (n, t, s) in rows]},
                       indent=1))
        return 0
    out("media and big-output tokens over %d transcripts (last %d days); entered context once, carried after" % (
        sessions, a.days))
    for k, (n, t, s) in rows:
        out("  %-38s %7d items  ~%9d tokens  in %d transcripts" % (k, n, t, s))
    if not rows:
        out("  none found")
    return 0


# ---------------------------------------------------------------- results (did tool output grow, and who asked for it)

INLINE_LIMIT = 10000        # what-if limit; Claude Code's own default is 30,000 characters (`bashOutputMaxChars`)
INLINE_RANGE = (4000, 128000)       # the values Claude Code accepts for that setting
PREVIEW_CHARS = 2000        # a longer result goes to a file, and this much of it stays in the context
COMPARE_MIN_REQUESTS = 100  # smaller groups are listed but not compared
_TAKE = re.compile(r"\b(?:head|tail)\s+(?:-n\s*)?-?(\d+)\b|-(?:First|Last|TotalCount|Tail)\s+(\d+)\b", re.I)
_SED = re.compile(r"\bsed\s+-n\s+(?:'([^']*)'|\"([^\"]*)\"|(\S+))")
_SED_LINES = re.compile(r"(\d+)(?:,(\d+))?p")
_LONE_TAKE = re.compile(r"\s*(?:head|tail|sed\s+-n|Get-Content|gc)\s[^|;&<>\n]*$", re.I)


def lines_asked(cmd):
    """Lines that a command asks for by number (head, tail, sed -n, -First, -TotalCount), and how many such ranges."""
    n = [int(a or b) for a, b in _TAKE.findall(cmd)]
    for script in _SED.findall(cmd):
        n += [int(b or a) - int(a) + 1 for a, b in _SED_LINES.findall("".join(script))]
    n = [x for x in n if 0 < x < 1000000]
    return sum(n), len(n)


def result_groups(root, days=0, by_version=False):
    """{(Claude Code version or "", model, effort, "main" or "sub"): counts and sizes}. Every request and every
    result counts once, also when a resumed session repeats it. No command text and no output text is kept."""
    import datetime
    import time as _t
    since = ((datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days))
             .strftime("%Y-%m-%dT%H:%M:%S") if days else "")
    groups, seen, files = {}, set(), 0
    for f in sorted(Path(root).rglob("*.jsonl")):
        if days and f.stat().st_mtime < _t.time() - days * 86400:
            continue
        files += 1
        uses = {}
        with open(f, encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                if '"assistant"' not in ln and '"tool_result"' not in ln:
                    continue
                try:
                    rec = json.loads(ln)
                except ValueError:
                    continue
                msg = rec.get("message") if isinstance(rec, dict) else None
                if not isinstance(msg, dict) or str(rec.get("timestamp") or "~") < since:
                    continue
                content = msg.get("content") if isinstance(msg.get("content"), list) else []
                if rec.get("type") == "assistant":
                    model = msg.get("model") or "?"
                    if model == "<synthetic>":
                        continue
                    key = (str(rec.get("version") or "?") if by_version else "", model, str(rec.get("effort") or "?"),
                           "sub" if rec.get("isSidechain") or "subagents" in f.parts else "main")
                    g = groups.setdefault(key, {"requests": 0, "chars": 0, "shell": [], "asked": [], "lone": []})
                    req = rec.get("requestId") or msg.get("id")
                    if req not in seen:
                        seen.add(req)
                        g["requests"] += 1
                    for c in content:
                        if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("id") not in seen:
                            inp = c.get("input") if isinstance(c.get("input"), dict) else {}
                            uses[c.get("id")] = (g, c.get("name"), str(inp.get("command") or ""))
                    continue
                for c in content:
                    hit = uses.pop(c.get("tool_use_id"), None) if isinstance(c, dict) else None
                    if not hit:
                        continue
                    seen.add(c["tool_use_id"])
                    g, name, cmd = hit
                    text = _content_text(c.get("content"))
                    g["chars"] += len(text)
                    if name not in ("Bash", "PowerShell"):
                        continue
                    g["shell"].append(len(text))
                    asked, ranges = lines_asked(cmd)
                    if ranges:
                        g["asked"].append(asked)
                    if ranges == 1 and _LONE_TAKE.match(cmd) and not c.get("is_error"):
                        g["lone"].append((len(text.splitlines()) or 1) / asked)
    return groups, files


def _middle(values):
    s = sorted(values)
    n = len(s)
    return None if not n else s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def result_stats(g, limit=INLINE_LIMIT):
    s = sorted(g["shell"])
    total = sum(s)
    over = [x for x in s if x > limit]
    return {"requests": g["requests"], "chars_per_request": round(g["chars"] / max(1, g["requests"])),
            "shell_calls": len(s), "median": round(_middle(s) or 0), "mean": round(total / len(s)) if s else 0,
            "p90": s[min(len(s) - 1, int(0.9 * len(s)))] if s else 0,
            "lines_asked": round(sum(g["asked"]) / len(g["asked"])) if g["asked"] else None,
            "over_limit_pct": round(100 * len(over) / len(s)) if s else 0,
            "kept_out_pct": round(100 * sum(x - PREVIEW_CHARS for x in over) / total) if total else 0}


def _numbers(name):
    return [int(x) for x in re.findall(r"\d+", name)]


def result_pairs(rows, by_version=False):
    """(newer key, older key) for groups that differ only in the model's version, or only in the version of Claude
    Code. Effort and main or subagent must match: a changed effort looks just like a changed model."""
    same = defaultdict(list)
    for key, r in rows.items():
        if r["requests"] >= COMPARE_MIN_REQUESTS:
            version, model, effort, where = key
            family = (model_key(model) or model).split("-")[0]
            same[(model if by_version else family, effort, where)].append(
                (_numbers(version) if by_version else _numbers(model_key(model) or ""), key))
    pairs = []
    for group in same.values():
        group.sort()
        if len(group) > 1 and group[-1][0] != group[-2][0]:
            pairs.append((group[-1][1], group[-2][1]))
    return sorted(pairs, key=lambda p: -rows[p[0]]["requests"])


def cmd_results(a):
    root = Path(a.root) if a.root else Path.home() / ".claude" / "projects"
    if not root.is_dir():
        sys.exit("no transcripts under %s" % root)
    if not INLINE_RANGE[0] <= a.limit <= INLINE_RANGE[1]:
        out("--limit must lie between %d and %d, the values Claude Code accepts" % INLINE_RANGE)
        return 2
    if a.days > 36500:
        sys.exit("--days must be at most 36500 (0: all)")
    by_version = a.by == "version"
    groups, files = result_groups(root, a.days, by_version)
    rows = {k: result_stats(g, a.limit) for k, g in groups.items()}
    lone = [x for g in groups.values() for x in g["lone"]]
    order = sorted(rows, key=(lambda k: (_numbers(k[0]), rows[k]["requests"])) if by_version
                   else lambda k: rows[k]["requests"], reverse=True)[:a.top]
    pairs = [p for p in result_pairs(rows, by_version) if rows[p[1]]["chars_per_request"]]
    ratio = lambda p: rows[p[0]]["chars_per_request"] / rows[p[1]]["chars_per_request"]
    name = lambda k: " ".join(x for x in (k[0], k[1]) if x)
    if a.json:
        out(json.dumps({"days": a.days, "transcripts": files, "limit": a.limit,
                        "groups": [{"version": k[0] or None, "model": k[1], "effort": k[2], "where": k[3], **rows[k]}
                                   for k in order],
                        "pairs": [{"newer": name(n), "older": name(o), "effort": n[2], "where": n[3],
                                   "ratio": round(ratio((n, o)), 2)} for n, o in pairs],
                        "received_of_asked": round(_middle(lone), 2) if lone else None, "lone_reads": len(lone)},
                       indent=1))
        return 0
    if not order:
        out("no requests found")
        return 0
    out("tool output by model and effort, %s, %d transcripts; sizes in characters" % (
        "last %d days" % a.days if a.days else "all days", files))
    w = max(len(name(k)) for k in order)
    head = "%-*s  %-7s %-5s %9s %12s | %11s %7s %7s %7s %12s %9s"
    out(head % (w, "model", "effort", "where", "requests", "per request", "shell calls", "median", "mean", "p90",
                "lines asked", "kept out"))
    for k in order:
        r = rows[k]
        out(head % (w, name(k), k[2], k[3], r["requests"], r["chars_per_request"], r["shell_calls"], r["median"],
                    r["mean"], r["p90"], "-" if r["lines_asked"] is None else r["lines_asked"],
                    "%d%%" % r["kept_out_pct"]))
    for n, o in pairs[:4]:
        r, q = rows[n], rows[o]
        asks = ("; a shell command asks for %d lines against %d" % (r["lines_asked"], q["lines_asked"])
                if r["lines_asked"] and q["lines_asked"] else "")
        out("%s takes in %.1fx the tool text per request of %s (%s effort, %s): %d against %d%s" % (
            name(n), ratio((n, o)), name(o), n[2], "main session" if n[3] == "main" else "subagents",
            r["chars_per_request"], q["chars_per_request"], asks))
    if len(lone) >= 5:
        m = _middle(lone)
        out("a command that only reads a range got %.2f of the lines it asked for (median of %d calls): %s" % (
            m, len(lone), "the output arrives whole, so its size is the agent's choice" if m >= 0.9
            else "the output is cut on the way, or the files are shorter than the range"))
    out("kept out: the share of shell text that an inline limit of %d characters would have left in a file "
        "(`bashOutputMaxChars`). An upper bound: a result that the agent opens again comes back" % a.limit)
    return 0


# ---------------------------------------------------------------- outline
# harvestwright: ishandutta2007-code-knowledge-graph https://github.com/ishandutta2007/Code-Knowledge-Graph tier - 2026-12-23
# (a symbol list with start and end lines in front of a ranged read; written fresh, no index and no parser to install)

_JS = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")
_NAME = r"[\w$]+"
_JS_FN = r"(?:async\s+)?(?:function\b|class\b|(?:<.*>\s*)?\(|<$|%s\s*=>)" % _NAME
_OUTLINE = {        # what opens an entry at file level (or in a class body), and which entries hold more of them
    "js": (re.compile(r"(?:(?:export|default|declare|abstract|async)\s+)*(?:function\b|(?:class|interface|(?:const\s+)?enum|namespace|module)\s+['\"]?%s"
                      r"|class\s*\{|global\s*\{|type\s+%s(?:.*=|\s*<)|(?:const|let|var)\s+%s\s*(?::.*)?=\s*%s)|export\s+default\s+%s"
                      r"|%s(?:\.%s)+\s*=\s*%s" % (_NAME, _NAME, _NAME, _JS_FN, _JS_FN, _NAME, _NAME, _JS_FN)),
           re.compile(r"(?:(?:public|private|protected|static|override|readonly|abstract|declare|async|get|set|accessor)\s+)*"
                      r"(?:\*\s*)?(?:#?%s|\[.+?\]|'.+?'|\".+?\")(?:\?|!)?(?:\s*(?:<.*>)?\(|<$|\s*(?::.*)?=\s*%s)" % (_NAME, _JS_FN)),
           re.compile(r"(?:.*[\s=(])?class\b|(?:export\s+|declare\s+)*(?:namespace|module|global)\b")),
    "go": (re.compile(r"func\b|type\s+\w+"), None, None),
    "rs": (re.compile(r"(?:pub(?:\([^)]*\))?\s+)?(?:(?:default|const|async|unsafe|extern(?:\s+'s')?)\s+)*"
                      r"(?:(?:fn|struct|enum|trait|union|mod|type)\s+\w+|impl\b|macro_rules!)"), None,
           re.compile(r"(?:pub(?:\([^)]*\))?\s+)?(?:unsafe\s+)?(?:trait|impl|mod)\b")),
}
_TEXT = {           # comments and strings: cut first, because their lines may start further left than the code
    "go": re.compile(r"//[^\n]*|/\*.*?(?:\*/|\Z)[ \t]*|`[^`]*`|\"(?:\\.|[^\"\\\n])*(?:\"|(?=\n)|\Z)|'(?:\\.|[^'\\\n]){1,12}'", re.S),
    "rs": re.compile(r"//[^\n]*|/\*.*?(?:\*/|\Z)[ \t]*|r(#*)\".*?\"\1|\"(?:\\.|[^\"\\])*(?:\"|\Z)|'(?:\\(?:u\{[^}]*\}|x..|.)|[^'\\\n])'", re.S),
    "js": re.compile(r"//[^\n]*|/\*|[`{}'\"/]"),
}
_LITERAL = {'"': re.compile(r"\"(?:\\.|[^\"\\\n])*\"", re.S), "'": re.compile(r"'(?:\\.|[^'\\\n])*'", re.S),
            "/": re.compile(r"/(?:\\.|\[(?:\\.|[^\]\\\n]){0,500}\]|[^/\\\[\n]){1,1000}/")}
_TEMPLATE = re.compile(r"\\.|`|\$\{", re.S)
_BEFORE_REGEX = re.compile(r"(?:[=(,:;!&|?{\[+*%~^-]|=>|\b(?:return|typeof|case|in|of|throw|else|yield|await))\s*\Z")
_ANY_DECL = re.compile(r"(?:[a-z]+\s+)*(?:def|class|function|func|fn|fun|interface|type|enum|struct|trait|impl|record|module|namespace)\s+\w")


def _indent(line):
    line = line.expandtabs(4)
    return len(line) - len(line.lstrip())


def _block_end(lines, i):
    """Last line of the entry that starts at line i, read from the indentation: a deeper line, or a closing bracket at
    the same depth, still belongs to it."""
    base, end, closed = _indent(lines[i]), i, False
    for j in range(i + 1, len(lines)):
        text = lines[j].strip()
        if not text:
            continue
        near = _indent(lines[j]) - base
        if near < 0 or (near == 0 and not re.match(r"[)}\]>|&{?:]|where\b|\w+:$", text)) or (closed and text[0] not in "|&?:>"):
            break
        end = j     # `}: Props &` or `}) =>` is still the signature; a type may go on with `| B` or `: B`
        closed = near == 0 and text[0] == "}" and text[-1] not in "{(&|:<,=?" and text[-2:] != "=>"
    return end


def _cut(text):
    """What stands in for a comment or string: its line breaks. What follows it on its last line keeps the indent of
    that line after a comment, and counts as deep inside after a string, wherever it starts."""
    n = text.count("\n")
    if text[:2] in ("//", "/*"):
        return "\n" * n + re.match(r"\s*", text[text.rfind("\n") + 1:]).group() if n else ""
    return "\n" * n + " " * 400 + "'s'" if n else "'s'"


def _cut_js(text):
    """JavaScript without its comments, strings, regexes and template strings; None when the backquotes do not pair or
    too much of the text looks like strings that never close."""
    parts, pos, done, start, close, waste = [], 0, 0, 0, 0, 0
    depth = []          # one number per open template string: 0 in its text, else the braces open since its `${`
    while True:
        m = (_TEMPLATE if depth and not depth[-1] else _TEXT["js"]).search(text, pos)
        if not m:
            return None if depth else "".join(parts) + text[done:]
        t, pos = m.group(), m.end()
        if depth and not depth[-1]:
            if t == "${":
                depth[-1] = 1
            elif t == "`":
                depth.pop()
                if not depth:
                    parts += text[done:start], _cut(text[start:pos])
                    done = pos
        elif t in "{}":
            if depth:
                depth[-1] += 1 if t == "{" else -1
        elif t == "`":
            start = start if depth else m.start()
            depth.append(0)
        else:
            if t == "/*":       # in JSX text (`<b>src/*</b>`) it opens no comment: nothing closes it, or not on that line
                close = text.find("*/", pos) if -1 < close < pos else close
                if close < 0 or (re.match(r"[\w.>@*-]", text[max(0, m.start() - 1)]) and "\n" in text[pos:close]):
                    continue
                pos = re.compile(r"[ \t]*").match(text, close + 2).end()
            elif t in _LITERAL:
                if t == "/" and not _BEFORE_REGEX.search(text[max(0, m.start() - 80):m.start()]):
                    continue    # a division, or the end of a JSX tag
                whole = _LITERAL[t].match(text, m.start())
                if not whole:   # an apostrophe in JSX text
                    line = text.find("\n", pos)
                    waste += 50_000 if t == "/" else (line if line > 0 else len(text)) - pos
                    if waste > 5_000_000:
                        return None
                    continue
                pos = whole.end()
            if not depth:
                parts += text[done:m.start()], _cut(text[m.start():pos])
                done = pos


def _undecorated(text):
    """The line without the decorators (`@Get('x') `) it starts with."""
    while re.match(r"@[\w$]", text):
        text, level = re.sub(r"^@[\w$.]+\s*", "", text), 0
        for k, c in enumerate(text if text[:1] == "(" else ""):
            level += (c == "(") - (c == ")")
            if not level:
                break
        text = text[k + 1:].lstrip() if text[:1] == "(" else text
    return text


def _outline_python(text):
    rows = []

    def walk(body, depth):
        for n in body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                rows.append((n.lineno, n.end_lineno, depth))
                if isinstance(n, ast.ClassDef):
                    walk(n.body, depth + 1)
            else:       # a def inside `if` or `try` at file or class level
                for part in ("body", "handlers", "orelse", "finalbody"):
                    walk(getattr(n, part, []), depth)
    walk(ast.parse(text).body, 0)
    return rows


def _outline_lines(lines, lang):
    top, member, holds = _OUTLINE[lang]
    rows, i, inside = [], 0, []      # inside: (last line, indent of its members, depth, their rule) of each open body
    while i < len(lines):
        text = _undecorated(lines[i].strip()[:300])
        while inside and i > inside[-1][0]:
            inside.pop()
        want = inside[-1][1] if inside else 0
        rule = inside[-1][3] if inside else top
        if lang == "js" and re.match(r"(?:export\s+)?(?:const|let|var)\s+%s\s*(?::(?:[^=]|=>)*)?=?$" % _NAME, text):
            text = " ".join(x.strip() for x in lines[i:min(_block_end(lines, i) + 1, i + 40)])[:2000]  # a type or a value on the next lines
        if not text or _indent(lines[i]) != want or not rule or not rule.match(text):
            i += 1
            continue
        end = _block_end(lines, i)
        rows.append((i + 1, end + 1, len(inside)))
        if holds and holds.match(text) and end > i:
            first = next((j for j in range(i + 1, end) if lines[j].strip() and _indent(lines[j]) > want), None)
            if first is not None:
                in_class = member and re.search(r"\bclass\b", text)
                inside.append((end, _indent(lines[first]), len(inside) + 1, member if in_class else top))
            i += 1
        else:
            i = end + 1
    return rows


def outline(text, ext):
    """(rows, exact): rows of (first line, last line, depth) for the declarations of a code file. exact is False when
    the language has no rule of its own, or the file could not be read by it, and only lines that open with a keyword
    such as `class` or `func` are found."""
    try:
        if ext in (".py", ".pyi"):
            return _outline_python(text), True
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        pass
    lang = "js" if ext in _JS else ext[1:]
    if lang in _OUTLINE:
        code = _cut_js(text) if lang == "js" else _TEXT[lang].sub(lambda m: _cut(m.group()), text)
        if code is not None:
            return _outline_lines(code.split("\n"), lang), True
    lines = text.split("\n")       # not splitlines(): it also breaks at form feeds, and Read and grep do not
    return [(i + 1, _block_end(lines, i) + 1, 0) for i, x in enumerate(lines) if _ANY_DECL.match(x.strip()[:300])], False


def cmd_outline(a):
    failed = 0
    for p in a.paths:
        try:
            data = Path(p).read_bytes()
        except OSError as e:
            print("outline: %s: %s" % (p, e.strerror or e), file=sys.stderr)
            failed = 1
            continue
        text = data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")
        text = text.replace("\r\n", "\n").replace("\r", " ")
        lines = text.split("\n")
        rows, exact = outline(text, Path(p).suffix.lower())
        shown = [r for r in rows if not a.match or a.match.lower() in lines[r[0] - 1].lower()]
        out("%s: %d lines, %d of %d entries" % (p, len(lines) - (lines[-1] == ""), len(shown), len(rows)))
        for first, last, depth in shown:
            sig = re.sub(r"\s*[{:]$", "", lines[first - 1].strip())
            out("%s%d-%d %s" % ("  " * depth, first, last, sig if len(sig) <= 110 else sig[:107] + "..."))
        if text.strip() and not (rows and exact):
            print("outline: %s: %s" % (p, "only lines that start with a keyword (class, func, ...); methods may be missing"
                  if rows else "nothing found, which does not prove that the file declares nothing"), file=sys.stderr)
    return failed


# ---------------------------------------------------------------- changed

def _snap_root(arg):
    return Path(arg or os.environ.get("TOKENWRIGHT_SNAPSHOTS") or SNAP_DIR_DEFAULT)


def _snap_name(path):
    return hashlib.sha1(str(Path(path).resolve()).lower().encode("utf-8")).hexdigest()[:16]


def _line_count(data):
    return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)


def cmd_changed(a):
    root = _snap_root(a.snapshots)
    root.mkdir(parents=True, exist_ok=True)
    unchanged = 0
    for p in a.paths:
        path = Path(p)
        meta_f = root / (_snap_name(path) + ".json")
        body_f = root / (_snap_name(path) + ".snap")
        if not path.is_file():
            out("missing   %s" % p)
            continue
        st = path.stat()
        old = json.loads(meta_f.read_text(encoding="utf-8")) if meta_f.exists() else None
        if old and old["size"] == st.st_size and old["mtime"] == st.st_mtime_ns:
            out("unchanged %s" % p)
            unchanged += 1
            continue
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if old and old["sha256"] == digest:
            out("unchanged %s (touched, same content)" % p)
            unchanged += 1
        elif not old:
            out("new       %s (%d lines, ~%d tokens): no snapshot yet; read it once" %
                (p, _line_count(data), tokens(len(data))))
        else:
            prev = body_f.read_bytes() if body_f.exists() else None
            if prev is None or b"\0" in data[:4096]:
                out("changed   %s (binary or no stored copy; read it)" % p)
            else:
                diff = list(__import__("difflib").unified_diff(
                    prev.decode("utf-8", "replace").splitlines(),
                    data.decode("utf-8", "replace").splitlines(),
                    "before", "after", n=a.context, lineterm=""))
                changed = sum(1 for d in diff if d[:1] in "+-" and d[:3] not in ("+++", "---"))
                out("changed   %s (%d changed lines; diff ~%d tokens vs whole file ~%d)" %
                    (p, changed, tokens(sum(len(d) + 1 for d in diff)), tokens(len(data))))
                if not a.quiet:
                    for d in diff[2:]:
                        out("  " + d)
        if not a.dry_run:
            meta_f.write_text(json.dumps({"path": str(path), "size": st.st_size,
                                          "mtime": st.st_mtime_ns, "sha256": digest}), encoding="utf-8")
            if len(data) <= SNAP_MAX_BYTES:
                body_f.write_bytes(data)
    if a.paths and unchanged == len(a.paths):
        out("all unchanged: skip the re-read")
    return 0


# ---------------------------------------------------------------- transcripts

def _content_text(c):
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "".join(_content_text(x.get("text") or x.get("content") or "") if isinstance(x, dict) else str(x)
                       for x in c)
    return "" if c is None else str(c)


# GitHub Copilot CLI events.jsonl (ai-docs/research/2026-11-16-other-agents-sessions.md)
_COPILOT_PREFIXES = ("tool.execution_", "session.usage_record")
# best-effort mapping; names not listed keep their own name
_COPILOT_TOOLS = {"bash": "Bash", "powershell": "PowerShell", "view": "Read", "read": "Read", "edit": "Edit",
                  "create": "Write", "write": "Write", "grep": "Grep", "rg": "Grep", "glob": "Glob", "web_fetch": "WebFetch"}


def _copilot_event(rec, seen):
    d = rec.get("data") or {}
    t = rec.get("type")
    if t == "session.usage_record":
        u = d.get("usage") or {}
        # inputTokens includes cache reads and writes (T-20261116-11); report the uncached rest like Claude's input_tokens
        rest = (u.get("inputTokens") or 0) - (u.get("cacheReadTokens") or 0) - (u.get("cacheWriteTokens") or 0)
        return "usage", {"input_tokens": max(0, rest), "output_tokens": (u.get("outputTokens") or 0)
                         + (u.get("reasoningTokens") or 0), "cache_read_input_tokens": u.get("cacheReadTokens"),
                         "cache_creation_input_tokens": u.get("cacheWriteTokens")}
    cid = d.get("toolCallId")
    if not cid or (t, cid) in seen:
        return None
    seen.add((t, cid))
    if t == "tool.execution_start":
        args = d.get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                args = {"command": args}
        if isinstance(args, dict) and "path" in args and "file_path" not in args:
            args = dict(args, file_path=args["path"])
        name = d.get("toolName") or "?"
        return "use", {"id": cid, "name": _COPILOT_TOOLS.get(name, name), "input": args if isinstance(args, dict) else {}}
    if t == "tool.execution_complete":
        r = d.get("result") or {}
        text = r.get("content") if isinstance(r, dict) else r
        return "result", {"id": cid, "text": _content_text(text), "error": d.get("success") is False}
    return None


def load_events(path, text=False):
    """Yield (kind, data) in order: ('use', {id,name,input}), ('result', {id,text,error}), ('usage', usage);
    with text=True also ('text', {}) for each non-empty assistant text block and ('user_text', {}) for each
    user message with text (not a tool result)."""
    seen_req, seen_block = set(), set()
    compacted, sent = False, None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict) and rec.get("subtype") == "compact_boundary":
                compacted = True    # the next request starts over from the summary
                continue
            if isinstance(rec, dict) and rec.get("type") in ("user", "attachment", "api-request"):
                sent = rec.get("timestamp") or sent     # what the next request carries: it goes out right after
            if isinstance(rec, dict) and str(rec.get("type", "")).startswith(_COPILOT_PREFIXES):
                ev = _copilot_event(rec, seen_block)
                if ev:
                    yield ev
                continue
            msg = rec.get("message") if isinstance(rec, dict) else None
            if not isinstance(msg, dict):
                continue
            req = rec.get("requestId") or msg.get("id")
            if msg.get("usage") and rec.get("type") == "assistant" and (not req or req not in seen_req):
                seen_req.add(req)   # one response spans several lines that repeat its usage
                yield "usage", dict(msg["usage"], _ts=sent or rec.get("timestamp"), _compacted=compacted)
                compacted, sent = False, None
            content = msg.get("content")
            if text and rec.get("type") == "user" and not rec.get("isMeta") and (
                    (isinstance(content, str) and content.strip()) or (isinstance(content, list) and any(
                        isinstance(c, dict) and c.get("type") == "text" and str(c.get("text") or "").strip()
                        for c in content))):
                yield "user_text", {}
            if not isinstance(content, list):
                continue
            for c in content:
                if not isinstance(c, dict):
                    continue
                kind = c.get("type")
                key = (kind, c.get("id") or c.get("tool_use_id"))
                if kind in ("tool_use", "tool_result") and key[1]:
                    if key in seen_block:   # transcripts sometimes repeat a record
                        continue
                    seen_block.add(key)
                if kind == "text" and text and rec.get("type") == "assistant" and str(c.get("text") or "").strip():
                    yield "text", {}
                elif kind == "tool_use":
                    yield "use", {"id": c.get("id"), "name": c.get("name", "?"), "input": c.get("input") or {}}
                elif kind == "tool_result":
                    yield "result", {"id": c.get("tool_use_id"), "text": _content_text(c.get("content")),
                                     "error": bool(c.get("is_error"))}


def latest_transcript():
    root = Path.home() / ".claude" / "projects"
    files = list(root.glob("*/*.jsonl"))
    if not files:
        sys.exit("no transcripts under %s" % root)
    return max(files, key=lambda p: p.stat().st_mtime)


def _norm_path(p):
    return str(p).replace("\\", "/").lower() if p else ""


def _bash_reads_whole(cmd):
    m = re.match(r"^\s*(?:cd [^&;]+(?:&&|;)\s*)?(cat|type|Get-Content)\s+(\"[^\"]+\"|\S+)\s*$", cmd or "")
    return m.group(2).strip('"') if m else None



CODE_EXTS = (".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".cs", ".rb", ".php", ".kt", ".swift", ".c", ".cpp", ".h", ".lua", ".sh", ".ps1")


def whole_read_hint(fp):
    """Fix hint for a whole read: code files get the outline, other files the search hint."""
    # harvestwright: acs-lean-ctx https://github.com/yvgude/lean-ctx note - 2026-12-04 (list the symbols first)
    if str(fp).lower().endswith(CODE_EXTS):
        return "tw.py outline FILE for the shape, then Read offset/limit"
    return "search first (Grep -n with -C), then Read offset/limit; or readwright outline"

def score(path):
    uses, sinks = {}, []
    usage = Counter()
    reads = defaultdict(list)     # path -> [turn index of read]
    edits = defaultdict(list)     # path -> [turn index of edit]
    last_fail = {}
    shell_runs = Counter()        # exact shell command -> runs
    fail_streak = [None, 0]       # tool name, failed calls in a row
    n = turn = 0
    at_turn = {}
    for kind, d in load_events(path):
        if kind == "usage":
            turn += 1
            for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"):
                usage[k] += int(d.get(k) or 0)
            cc = d.get("cache_creation") if isinstance(d.get("cache_creation"), dict) else {}
            usage["cache_write_1h"] += int(cc.get("ephemeral_1h_input_tokens") or 0)
            usage["cache_write_5m"] += int(cc.get("ephemeral_5m_input_tokens") or 0)
            usage["turns"] += 1
            continue
        if kind == "use":
            n += 1
            uses[d["id"]] = (n, d)
            at_turn[n] = turn
            continue
        if d["id"] not in uses:
            continue
        i, u = uses[d["id"]]
        name, inp, text = u["name"], u["input"], d["text"]
        size = len(text)
        if name == "Read" and str(inp.get("file_path") or "").lower().endswith(IMAGE_EXT):
            size = int(IMAGE_TOKENS * CHARS_PER_TOKEN)
        fp = _norm_path(inp.get("file_path") or inp.get("path") or inp.get("notebook_path"))
        if name in ("Edit", "Write", "MultiEdit", "NotebookEdit") and fp:
            edits[fp].append(i)
        if name == "Read" and fp and not d["error"]:
            lines = text.count("\n") + 1
            prev = reads[fp]
            # a second whole read is counted once, as a repeat read
            if lines >= BIG_FILE_LINES and not prev and not inp.get("offset") and not inp.get("limit"):
                sinks.append(("whole-read", tokens(size), i, "Read %s whole (%d lines)" % (fp, lines),
                              whole_read_hint(fp)))
            if prev:
                edited_between = any(prev[-1] < e < i for e in edits[fp])
                own_edit = edited_between and not inp.get("offset")
                label = "re-read after own edit" if own_edit else "repeat read"
                fix = ("trust the Edit result; re-read only the changed range" if own_edit
                       else "keep the facts from the first read, or `tw.py changed` to skip unchanged files")
                sinks.append((label, tokens(size), i, "Read %s again (%d reads)" % (fp, len(prev) + 1), fix))
            reads[fp].append(i)
        whole = _bash_reads_whole(inp.get("command", "")) if name in ("Bash", "PowerShell") else None
        if whole:
            sinks.append(("shell-cat", tokens(size), i, "%s printed %s whole" % (name, whole),
                          "grep -n / sed -n 'a,bp' / head; or the Read tool with a range"))
        elif size >= BIG_OUTPUT_CHARS and name != "Read":
            what = (inp.get("command") or inp.get("pattern") or inp.get("url") or inp.get("query") or "")[:70]
            sinks.append(("big-output", tokens(size), i, "%s output %d chars: %s" % (name, size, what),
                          "trim at the source: head, --stat, -q, Grep head_limit, files_with_matches; "
                          "or a subagent/local-delegate that returns only the answer"))
        cmd = (inp.get("command") or "").strip() if name in ("Bash", "PowerShell") else ""
        if cmd and not d["error"]:
            shell_runs[cmd] += 1
            if shell_runs[cmd] >= POLL_RUNS:   # about p99 of sessions (R-20261030-10)
                sinks.append(("poll", tokens(size), i, "%s ran the same command %d times: %s" % (
                    name, shell_runs[cmd], cmd[:60]), "wait with a background until-loop or Monitor "
                    "that prints only the change; or `tw.py changed`"))
        key = (name, json.dumps(inp, sort_keys=True)[:300])
        if d["error"]:
            fail_streak = [name, fail_streak[1] + 1 if fail_streak[0] == name else 1]
            if fail_streak[1] == DEBUG_LOOP_ERRORS:   # about p99 of sessions (R-20261031-1)
                sinks.append(("debug-loop", tokens(size), i, "%s failed %d times in a row" % (name, fail_streak[1]),
                              "stop and read the errors together; test the cause in isolation before the next try"))
        else:
            fail_streak = [None, 0]
        if d["error"]:
            if key in last_fail:
                sinks.append(("retry", tokens(size + len(key[1])), i, "%s failed again with the same input" % name,
                              "read the error and change the call; never resend it unchanged"))
            last_fail[key] = i
    # a sink is paid again as cache read on every later turn until compaction or /clear
    sinks = [s + (s[1] * max(0, turn - at_turn.get(s[2], turn)),) for s in sinks]
    for req, w, gap, cause, ttl in cache_busts(path):   # a bust is paid once, as cache write; nothing carried
        what = "request %d re-wrote %d cache tokens " % (req, w)
        if cause == "compaction":
            sinks.append((cause, w, req, what + "after a compaction", "the price of compacting, no pause: hand "
                          "off before the context fills, and keep big outputs out of it", 0))
            continue
        if cause == "tools":
            what, fix = what + "right after ToolSearch", ("a tool load can change the start of the prompt: "
                "load what you need in the first turns, in one select:a,b,c call")
        elif cause == "change":
            what, fix = what + "only %s after the last one" % _dur(gap), ("too short a gap for the cache to "
                "expire: the model, the tools or the system prompt changed; change them at the start or not at all")
        else:
            what += ("after %s idle" % _dur(gap)) if gap is not None else "idle gap unknown"
            fix = "a pause over the cache TTL (%s from request to request) re-writes the whole prefix: %s" % (
                ("1h", "finish or hand off before a long break") if ttl > CACHE_TTL else
                ("5m", "wait for a slow tool in slices under 5 minutes, or hand off before a long break"))
        sinks.append(("cache-bust", w, req, what, fix, 0))
    return sinks, usage, n


def _dur(s):
    return "%dh%02dm" % (s // 3600, s % 3600 // 60) if s >= 3600 else "%dm%02ds" % (s // 60, s % 60)


# harvestwright: kitaekatt-cache-report https://github.com/kitaekatt/plugins-kit/tree/main/plugins/cache-kit tier - 2026-11-28
# harvestwright: alla-headroom https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/advanced_llm_apps/llm_optimization_tools/headroom_context_optimization adopt-partly - 2026-12-03
# Cache hit rate, TTL split and cache-bust detection: idea from cache-kit (kitaekatt/plugins-kit, MIT), written fresh.
CACHE_BUST_SHARE = 0.5      # after the first request, a cache write above this share of the request's input is a bust
CACHE_KEPT_SHARE = 0.9      # unless this share of the last request's input was read back: then the write is new text
CACHE_TTL = 300             # seconds a cache lives from the last request that used it; 3600 when written for an hour


def _ts_seconds(ts):
    import datetime as _dt
    try:
        return _dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def cache_busts(path):
    """Requests (after the first) that lost the cache: (request no., write tokens, gap s, cause, cache lifetime s).
    The cause is compaction, pause (sent later than the lifetime after the last request), tools (a ToolSearch
    call came right before) or change. Times are when a request was sent: an answer is stamped when it is done."""
    busts, prev, before, req, tools, compacted, ttl = [], None, 0, 0, False, False, CACHE_TTL
    for k, d in load_events(path):
        if k == "use" and d["name"] == "ToolSearch":
            tools = True
        if k != "usage":
            continue
        req += 1
        compacted = compacted or bool(d.get("_compacted"))
        w, kept = (int(d.get("cache_%s_input_tokens" % x) or 0) for x in ("creation", "read"))
        sent = w + int(d.get("input_tokens") or 0) + kept
        if not sent:
            continue    # an error or limit notice, not a request: it touched no cache
        t = _ts_seconds(d.get("_ts")) if d.get("_ts") else None
        gap = int(t - prev) if t is not None and prev is not None else None
        prev = t if t is not None else prev
        if before and w > CACHE_BUST_SHARE * sent and (compacted or kept < CACHE_KEPT_SHARE * before):
            busts.append((req, w, gap, "compaction" if compacted else "pause" if gap is None or gap >= ttl else
                          "tools" if tools else "change", ttl))
        if w:
            ttl = 3600 if (d.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") else CACHE_TTL
        before, tools, compacted = sent, False, False
    return busts


READ_ONLY_TOOLS = {"Read", "Grep", "Glob", "WebFetch", "WebSearch", "ToolSearch", "LS", "NotebookRead"}
SHELL_TOOLS = {"Bash", "PowerShell"}


_DEP_TOKEN = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.\-/\\]*")


def _dep_tokens(s):
    """Distinctive tokens: words and paths of 4+ characters and numbers of 2+ digits, whole and per part."""
    out = set()
    for m in _DEP_TOKEN.findall(s or ""):
        for t in [m.strip(".-/\\")] + re.split(r"[/\\]", m) + re.split(r"[./\\-]", m) + re.findall(r"\d+", m):
            t = t.lower()
            if len(t) >= 4 or (len(t) >= 2 and t.isdigit()):
                out.add(t)
    return out


def _uses_output(cmd1, out1, cmd2):
    """True when the second command carries a token from the first call's output that the first command lacked."""
    return bool((_dep_tokens(cmd2) & _dep_tokens(out1)) - _dep_tokens(cmd1))


def _cmd(inp):
    return str(inp.get("command") or inp.get("script") or "") if isinstance(inp, dict) else ""


def turn_economics(path):
    """Round trips: tool turns, single-call share, back-to-back lone read-only calls that one turn could
    have batched, what one more turn re-sends now (the last request's context), and shell turns that a
    guard could have run: a lone shell call with no assistant or user text right after a lone shell call
    that succeeded (back_to_back), and of those the ones whose command uses nothing from that call's
    output (chainable: it needed only the success)."""
    # harvestwright: 2610.32813 https://arxiv.org/abs/2610.32813 tier - 2026-12-16
    # (HarnessMinusMinus: a step that needs only the last step's success is a guard, not a model turn)
    turns, last_sent, texts, ids, errors, outs, cmds, user_gap = [], 0, [], [], {}, {}, {}, False
    for kind, d in load_events(path, text=True):
        if kind == "usage":
            turns.append([])
            texts.append(user_gap)
            user_gap = False
            ids.append([])
            last_sent = sum(int(d.get(k) or 0) for k in
                            ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        elif kind == "text" and turns:
            texts[-1] = True
        elif kind == "user_text":
            user_gap = True
        elif kind == "use" and turns:
            turns[-1].append(d["name"])
            ids[-1].append(d["id"])
            cmds[d["id"]] = _cmd(d["input"])
        elif kind == "result":
            errors[d["id"]] = d["error"]
            outs[d["id"]] = d["text"]
    shell_turns = chainable = back_to_back = 0
    for k, t in enumerate(turns):
        if len(t) != 1 or t[0] not in SHELL_TOOLS:
            continue
        shell_turns += 1
        p = turns[k - 1] if k else []
        if (not texts[k] and len(p) == 1 and p[0] in SHELL_TOOLS and ids[k - 1][0] in errors
                and not errors[ids[k - 1][0]]):
            back_to_back += 1
            a, b = ids[k - 1][0], ids[k][0]
            if not _uses_output(cmds.get(a), outs.get(a), cmds.get(b)):
                chainable += 1
    tool_turns = [t for t in turns if t]
    if not tool_turns:
        return None
    single = sum(1 for t in tool_turns if len(t) == 1)
    serial = sum(1 for x, y in zip(tool_turns, tool_turns[1:])
                 if len(x) == len(y) == 1 and x[0] in READ_ONLY_TOOLS and y[0] in READ_ONLY_TOOLS)
    return {"tool_turns": len(tool_turns), "single_call_pct": round(100.0 * single / len(tool_turns), 1),
            "serial_read_pairs": serial, "next_turn_context_tokens": last_sent,
            "shell_turns": shell_turns, "chainable_turns": chainable, "back_to_back_turns": back_to_back}


def turn_line(t):
    return ("round trips: %d tool turns, %.0f%% single-call; %d lone read-only calls right after another "
            "(batch them); one more turn re-sends ~%d context tokens" % (
                t["tool_turns"], t["single_call_pct"], t["serial_read_pairs"], t["next_turn_context_tokens"]))


def chainable_line(t):
    if not t.get("shell_turns"):
        return None
    return ("chainable: %d of %d shell turns (%.0f%%) followed an OK shell result with no text and used none of "
            "its output: chain with && (back_to_back %d)" % (
                t["chainable_turns"], t["shell_turns"], 100.0 * t["chainable_turns"] / t["shell_turns"],
                t.get("back_to_back_turns", 0)))


def cache_line(usage):
    sent = usage["input_tokens"] + usage["cache_read_input_tokens"] + usage["cache_creation_input_tokens"]
    if not sent:
        return None
    return "cache hit %.1f%%, writes 1h %d / 5m %d" % (100.0 * usage["cache_read_input_tokens"] / sent,
                                                      usage["cache_write_1h"], usage["cache_write_5m"])


LONG_CONTEXT = 400000       # where Claude Code compacts by default on a 1M model; the price per token does not change


def context_sizes(path):
    """Context tokens sent per request (input + cache read + cache write), in order."""
    return [int(d.get("input_tokens") or 0) + int(d.get("cache_read_input_tokens") or 0)
            + int(d.get("cache_creation_input_tokens") or 0) for k, d in load_events(path) if k == "usage"]


# harvestwright: paper 2612.05657 https://arxiv.org/abs/2612.05657 tier - 2026-12-21
COMPACT_SUMMARY = 18000     # tokens a compaction leaves above the first request: median of 645 Claude Code
                            # compactions in the paper's public per-call records (quartiles 12K and 32K)
QUICK_RECOMPACT = 2         # a compaction this few requests after the last one: too little room left to work


def compaction_replay(sizes, window, summary=COMPACT_SUMMARY):
    """Replay a session as if it compacted at `window` context tokens: (context tokens, compactions, quick).
    When the context passes `window`, the compaction request sends the whole context once more, and the
    request after it carries the first request's size plus `summary` plus that request's own new tokens.
    `quick` counts compactions that follow the previous one within QUICK_RECOMPACT requests. A drop in the
    transcript itself (its own compaction or /clear) is kept. Not counted: the extra turns, summary output
    and cache writes that early compaction adds (arXiv 2612.05657 measured those as the bigger cost).
    Idea from tokendoctor (https://github.com/localixai/tokendoctor, MIT), re-implemented."""
    if not sizes:
        return 0, 0, 0
    base = sizes[0]
    drop = total = compactions = quick = 0
    prev, last = base, None
    for i, c in enumerate(sizes):
        if c - drop < min(c, base):          # the session shrank on its own: replay from its real size
            drop = 0
        if c - drop > window:
            total += c - drop                # the compaction request re-sends the context
            compactions += 1
            if last is not None and i - last <= QUICK_RECOMPACT:
                quick += 1
            last = i
            drop = max(0, c - (base + summary + max(0, c - prev)))
        total += c - drop
        prev = c
    return total, compactions, quick


def window_replay(sizes, window, summary=COMPACT_SUMMARY):
    """Context tokens if the session had compacted at `window` (see compaction_replay)."""
    return compaction_replay(sizes, window, summary)[0]


def long_share(sizes, limit=LONG_CONTEXT):
    total = sum(sizes)
    return (100.0 * sum(c for c in sizes if c > limit) / total) if total else 0.0


def subagent_files(path):
    """Subagent transcripts of a session: <session>/subagents/**/*.jsonl beside <session>.jsonl."""
    d = path.with_suffix("") / "subagents"
    return sorted(d.rglob("*.jsonl")) if d.is_dir() else []


def cmd_score(a):
    path = Path(a.transcript) if a.transcript else latest_transcript()
    sinks, usage, n = score(path)
    sub = None
    for f in ([] if a.no_subagents else subagent_files(path)):
        s_sinks, s_usage, _n = score(f)
        sub = sub or {"count": 0, "tool_calls": 0, "usage": Counter(), "waste_tokens": 0}
        sub["count"] += 1
        sub["tool_calls"] += _n
        sub["usage"].update(s_usage)
        sub["waste_tokens"] += sum(s[1] for s in s_sinks)
        tag = "[subagent %s] " % f.stem.replace("agent-", "")[:8]
        sinks += [s[:3] + (tag + s[3],) + s[4:] for s in s_sinks]
    by_kind = Counter()
    for k, t, *_ in sinks:
        by_kind[k] += t
    total_waste = sum(by_kind.values())
    carried = sum(s[5] for s in sinks)
    sizes = context_sizes(path)
    ctx = {"context_tokens": sum(sizes), "long_context_share_pct": round(long_share(sizes), 1)}
    if a.window or a.summary is not None:
        if a.window <= 0 or (a.summary is not None and a.summary < 0):
            out("--window must be a positive token count and --summary 0 or more")
            return 2
        summary = COMPACT_SUMMARY if a.summary is None else a.summary
        w, k, q = compaction_replay(sizes, a.window, summary)
        ctx.update({"window": a.window, "summary_tokens": summary, "context_tokens_at_window": w,
                    "compactions_at_window": k, "quick_recompactions_at_window": q})
    rt = turn_economics(path)
    if a.json:
        out(json.dumps({"transcript": str(path), "tool_calls": n, **ctx, **({"round_trips": rt} if rt else {}), "waste_per_100_calls": _rate(total_waste, n + (sub["tool_calls"] if sub else 0)), "usage": usage, "waste_by_kind": by_kind,
                        **({"subagents": sub} if sub else {}),
                        "carried_cache_read_tokens": carried,
                        "sinks": [dict(zip(("kind", "tokens", "call", "what", "fix", "carried"), s)) for s in
                                  sorted(sinks, key=lambda s: -s[1])[:a.top]]}, indent=1))
        return 0
    out("transcript %s" % path)
    if a.compare:
        compare_line(path, total_waste, n, a.compare)
    if usage:
        out("turns %d, tool calls %d; input %d, cache read %d, cache write %d, output %d tokens" % (
            usage["turns"], n, usage["input_tokens"], usage["cache_read_input_tokens"],
            usage["cache_creation_input_tokens"], usage["output_tokens"]))
    if usage and cache_line(usage):
        out(cache_line(usage))
    if rt:
        out(turn_line(rt))
        if chainable_line(rt):
            out(chainable_line(rt))
    if sizes:
        out("context sent %d tokens; %.0f%% of it in requests above %dK context" % (
            ctx["context_tokens"], ctx["long_context_share_pct"], LONG_CONTEXT // 1000))
    if a.window and sizes:
        w, k, q = (ctx[x] for x in ("context_tokens_at_window", "compactions_at_window",
                                    "quick_recompactions_at_window"))
        out("if compacted at %dK: ~%d context tokens (%+.0f%%), %d compactions, each resending the context "
            "and leaving ~%dK of summary" % (a.window // 1000, w, 100.0 * (w - ctx["context_tokens"]) /
                                              max(1, ctx["context_tokens"]), k, ctx["summary_tokens"] // 1000))
        if q:
            out("  %d of them came within %d requests of the last: the window leaves no room to work, and "
                "Claude Code stops a session that keeps re-compacting" % (q, QUICK_RECOMPACT))
        if k:
            out("  context tokens only, not cost: the extra turns, output and cache writes are missing. Measured "
                "in Claude Code (arXiv 2612.05657): compacting at 100.8K instead of 167K cost 1.70x per run "
                "with tokens sent about flat; never compacting cost 0.94x")
    if sub:
        u = sub["usage"]
        out("subagents %d: turns %d; input %d, cache read %d, cache write %d, output %d tokens (not in the line above)" % (
            sub["count"], u["turns"], u["input_tokens"], u["cache_read_input_tokens"],
            u["cache_creation_input_tokens"], u["output_tokens"]))
    if not sinks:
        out("no sinks found")
        return 0
    out("estimated avoidable ~%d tokens entered context; carried on later turns as ~%d cache-read tokens "
        "(billed at 0.1x input or less: 0.05x Opus and Sonnet 5.5 and 5.6, 0.025x Fable 5.1 and 5.2)"
        % (total_waste, carried))
    for k, t in by_kind.most_common():
        out("  %-22s ~%d" % (k, t))
    out("top sinks:")
    for k, t, i, what, fix, _c in sorted(sinks, key=lambda s: -s[5])[:a.top]:
        out("  ~%6d  #%-4d %-22s %s\n          fix: %s" % (t, i, k, what, fix))
    return 0


def _rate(waste, calls):
    return round(100.0 * waste / calls) if calls else 0


def compare_line(path, waste, calls, last):
    """Waste per 100 tool calls against the best and median of the newest past sessions in the same project."""
    past = sorted((p for p in path.parent.glob("*.jsonl") if p != path), key=lambda p: -p.stat().st_mtime)[:last]
    rates = []
    for p in past:
        sinks, _u, n = score(p)
        if n >= COMPARE_MIN_CALLS:
            rates.append((_rate(sum(s[1] for s in sinks), n), p.name))
    if not rates:
        out("compare: no past session in %s with %d+ tool calls" % (path.parent.name, COMPARE_MIN_CALLS))
        return
    rates.sort()
    out("compare: ~%d waste tokens per 100 calls; best of %d past sessions here ~%d (%s), median ~%d" % (
        _rate(waste, calls), len(rates), rates[0][0], rates[0][1], rates[len(rates) // 2][0]))


# ---------------------------------------------------------------- repeats

def _norm_cmd(cmd):
    cmd = re.sub(r"^\s*cd\s+(\"[^\"]*\"|\S+)\s*(&&|;)\s*", "", cmd or "")
    cmd = re.sub(r"\"[^\"]*\"|'[^']*'", "<s>", cmd)
    cmd = re.sub(r"\d+", "<n>", cmd)
    cmd = re.sub(r"[A-Za-z]:[\\/]\S+|/\S+", "<path>", cmd)
    return " ".join(cmd.split())[:120]


def cmd_repeats(a):
    files = [Path(p) for p in a.transcripts] or sorted(
        (Path.home() / ".claude" / "projects").glob("*/*.jsonl"), key=lambda p: p.stat().st_mtime)[-a.last:]
    seen = Counter()
    where = defaultdict(set)
    for f in files:
        cmds = [_norm_cmd(d["input"].get("command")) for k, d in load_events(f)
                if k == "use" and d["name"] in ("Bash", "PowerShell") and d["input"].get("command")]
        grams = set()
        for size in range(a.min_len, a.max_len + 1):
            for j in range(len(cmds) - size + 1):
                g = tuple(cmds[j:j + size])
                if len(set(g)) == len(g):
                    grams.add(g)
        for g in grams:
            seen[g] += 1
            where[g].add(f.name)
    hits = [(g, c) for g, c in seen.items() if c >= a.min_sessions]
    # keep the longest sequences; drop ones contained in a longer hit with the same count
    hits.sort(key=lambda x: (-x[1], -len(x[0])))
    kept = []
    for g, c in hits:
        s = " \n ".join(g)
        if any(c == c2 and s in " \n ".join(g2) for g2, c2 in kept):
            continue
        kept.append((g, c))
    out("%d transcripts scanned; %d sequences repeat in >= %d sessions" % (len(files), len(kept), a.min_sessions))
    for g, c in kept[:a.top]:
        out("\n%d sessions, %d steps -> script candidate (see tokenwright references/scripting.md):" % (c, len(g)))
        for cmd in g:
            out("    " + cmd)
    return 0


# ---------------------------------------------------------------- skill

def _frontmatter(text):
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    head, body = text[3:end], text[end + 4:]
    fm, key = {}, None
    for line in head.splitlines():
        m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if m:
            key = m.group(1)
            fm[key] = m.group(2).strip().strip("'\"")
        elif key and line.startswith((" ", "\t")):
            fm[key] = (fm[key] + " " + line.strip()).strip()
    return fm, body


def skill_report(sdir):
    sdir = Path(sdir)
    skill_md = sdir / "SKILL.md"
    text = skill_md.read_text(encoding="utf-8", errors="replace")
    fm, body = _frontmatter(text)
    desc = fm.get("description", "")
    findings = []
    body_lines = body.count("\n")
    others = [p for p in sdir.rglob("*") if p.is_file() and p != skill_md and "__pycache__" not in p.parts
              and "evals" not in p.relative_to(sdir).parts and p.suffix in (".md", ".txt", ".json") and p.name not in ("CHANGELOG.md", "LEARNINGS.md",
                                                                            "RESEARCH.md", "TESTS.md",
                                                                            "MAINTENANCE.md", "evergreen.json")]
    if len(desc) > 1024:
        findings.append((tokens(len(desc) - 600), "description is %d chars (limit 1024 on some hosts); "
                         "it loads in every session: keep triggers, drop explanation" % len(desc)))
    elif len(desc) > 600:
        findings.append((tokens(len(desc) - 600), "description is %d chars; every session pays for it. "
                         "Aim near 300-600: what it does plus trigger phrases" % len(desc)))
    if body_lines > 500:
        findings.append((tokens(len(body)) // 2, "SKILL.md body is %d lines; move procedures and tables to "
                         "references/ loaded on demand (aim under 200-500)" % body_lines))
    code_blocks = re.findall(r"```[^\n]*\n(.*?)```", body, re.S)
    long_code = [c for c in code_blocks if c.count("\n") >= 25]
    if long_code:
        findings.append((tokens(sum(len(c) for c in long_code)), "%d code block(s) of 25+ lines in SKILL.md: "
                         "ship them as scripts the agent runs instead of text it reads" % len(long_code)))
    steps = len(re.findall(r"^\s*\d+\.\s", body, re.M))
    if steps >= 15 and not (sdir / "scripts").exists():
        findings.append((tokens(len(body)) // 4, "%d numbered steps and no scripts/: a fixed procedure this long "
                         "is a script candidate (tokenwright references/scripting.md)" % steps))
    # a file is findable if SKILL.md names it, or an index SKILL.md names does
    names = re.compile(r"[\w./-]+\.(?:md|py|json|txt|sh|ps1)")
    named = {Path(x).name for x in names.findall(body)}
    for p in others:
        if p.suffix == ".md" and p.name in named:
            named |= {Path(x).name for x in names.findall(p.read_text(encoding="utf-8", errors="replace"))}
    for p in others:
        rel = p.relative_to(sdir).as_posix()
        if p.name not in named and p.stat().st_size > 2000:
            findings.append((0, "%s (~%d tokens) is never named in SKILL.md, so the agent cannot find it on "
                             "demand: link it with when to read it, or delete it" % (rel, tokens(p.stat().st_size))))
    # pictures cost by pixels, not bytes; one whose header cannot be parsed counts as a full-size image
    pics = [image_tokens(p) or IMAGE_TOKENS for p in sdir.rglob("*") if p.is_file()
            and p.suffix.lower() in IMAGE_EXT and "evals" not in p.relative_to(sdir).parts]
    return {"skill": fm.get("name", sdir.name), "always_tokens": tokens(len(desc) + len(fm.get("name", ""))),
            "trigger_tokens": tokens(len(text)), "images": len(pics), "image_tokens": sum(pics),
            "on_demand_tokens": tokens(sum(p.stat().st_size for p in others)) + sum(pics), "findings": findings}


def cmd_skill(a):
    root = Path(a.dir)
    dirs = [root] if (root / "SKILL.md").exists() else sorted(p.parent for p in root.rglob("SKILL.md")
                                                                         if "evals" not in p.relative_to(root).parts)
    if not dirs:
        sys.exit("no SKILL.md under %s" % root)
    reps = [skill_report(d) for d in dirs]
    if a.json:
        out(json.dumps(reps, indent=1))
        return 0
    out("%-28s %8s %9s %10s" % ("skill", "always", "on-trigger", "on-demand"))
    for r in reps:
        out("%-28s %8d %9d %10d" % (r["skill"][:28], r["always_tokens"], r["trigger_tokens"], r["on_demand_tokens"]))
    out("always = name + description, paid by every session where the skill is listed")
    for r in reps:
        if r["images"]:
            out("%s: on-demand includes %d image(s), ~%d tokens by pixel size (one per %d x %d pixels, at most %d each)"
                % (r["skill"], r["images"], r["image_tokens"], IMAGE_PATCH, IMAGE_PATCH, IMAGE_CAP))
    # the same finding in 3+ skills folds into one line, so it cannot bury the rest (T-20261117-5)
    groups = {}
    for r in reps:
        for t, m in r["findings"]:
            groups.setdefault(re.sub(r"\d+", "N", m), []).append((t, r["skill"], m))
    allf = []
    for g in groups.values():
        if len(g) >= 3:
            names = ", ".join(s for _, s, _ in g[:4]) + (", ..." if len(g) > 4 else "")
            allf.append((sum(t for t, _, _ in g), "%d skills (%s)" % (len(g), names), g[0][2]))
        else:
            allf.extend(g)
    allf.sort(key=lambda x: -x[0])
    if allf:
        out("\nsavings, largest first:")
        for t, s, m in allf:
            out("  ~%5d  %s: %s" % (t, s, m))
    else:
        out("\nno obvious savings")
    return 0


# ---------------------------------------------------------------- estimate

def cmd_estimate(a):
    total = 0
    for p in a.paths:
        for f in ([Path(p)] if Path(p).is_file() else [x for x in Path(p).rglob("*") if x.is_file()]):
            n = f.stat().st_size
            total += n
            if not a.total_only:
                out("%8d  %s" % (tokens(n), f))
    out("%8d  total (~tokens)" % tokens(total))
    return 0


# ---------------------------------------------------------------- startdocs

READ_SPILL_TOKENS = 25000   # a whole-file Read over this fails or spills to disk
STARTDOC_WARN_TOKENS = 8000  # a doc every session loads whole should stay under this
STARTDOC_GLOBS = ("AGENTS.md", "CLAUDE.md", "ai-docs/HANDOFF.md", "ai-docs/INDEX.md",
                  "ai-docs/plans/*continue-prompt*.md", "skills/*/SKILL.md")


def _doc_sections(text):
    secs, head, start = [], "(top)", 0
    lines = text.splitlines(keepends=True)
    pos = 0
    for ln in lines:
        if ln.startswith("## "):
            secs.append((head, pos - start))
            head, start = ln.strip(), pos
        pos += len(ln)
    secs.append((head, pos - start))
    return sorted(({"heading": h, "tokens": tokens(n)} for h, n in secs if n), key=lambda x: -x["tokens"])


def cmd_startdocs(a):
    paths = list(a.paths)
    if not paths:
        root = Path(a.root)
        for g in STARTDOC_GLOBS:
            paths += sorted(str(p) for p in root.glob(g) if p.is_file())
    docs = []
    for p in paths:
        text = Path(p).read_text(encoding="utf-8", errors="replace")
        t = tokens(len(text))
        flag = "spill" if t > READ_SPILL_TOKENS else "warn" if t > a.warn else "ok"
        docs.append({"path": p, "tokens": t, "flag": flag,
                     "sections": _doc_sections(text)[:3] if flag != "ok" else []})
    docs.sort(key=lambda d: -d["tokens"])
    if a.json:
        out(json.dumps({"warn": a.warn, "spill": READ_SPILL_TOKENS, "docs": docs}, indent=1))
    else:
        for d in docs:
            out("%8d  %-5s  %s" % (d["tokens"], d["flag"], d["path"]))
            for s in d["sections"]:
                out("          %6d  %s" % (s["tokens"], s["heading"]))
        out("warn > %d tokens; spill > %d (a whole Read fails). Move the biggest sections to linked files." % (a.warn, READ_SPILL_TOKENS))
    return 1 if a.strict and any(d["flag"] != "ok" for d in docs) else 0


# ---------------------------------------------------------------- hook

def cmd_hook(a):
    mode = os.environ.get("TOKENWRIGHT_HOOKS", "").lower()
    if mode not in ("warn", "block", "1", "on"):
        return 0
    try:
        ev = json.load(sys.stdin)
    except ValueError:
        return 0
    name, inp = ev.get("tool_name", ""), ev.get("tool_input") or {}
    msg = None
    # A ranged or allow_large read is a choice the agent already made: say nothing (arXiv:2612.02442).
    if a.when == "pre" and name == "Read" and not (inp.get("offset") or inp.get("limit") or inp.get("allow_large")):
        fp = inp.get("file_path", "")
        try:
            size = os.path.getsize(fp)
        except OSError:
            size = 0
        est = image_tokens(fp) if str(fp).lower().endswith(IMAGE_EXT) else None
        if est is not None:     # an image costs by its pixels; searching it or reading a range makes no sense
            if est > IMAGE_WARN_TOKENS:
                msg = ("tokenwright: %s is an image of ~%d tokens (one per %d x %d pixels). If a smaller copy "
                       "or a crop shows what you need, read that instead." % (fp, est, IMAGE_PATCH, IMAGE_PATCH))
        elif size > BIG_FILE_LINES * 60:
            msg = ("tokenwright: %s is ~%d tokens. If you need a few lines, Grep -n for them and Read with "
                   "offset/limit instead." % (fp, tokens(size)))
            if mode == "block":
                json.dump({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                  "permissionDecisionReason": msg}}, sys.stdout)
                return 0
        if msg and not nudge_once(ev, fp):
            msg = None      # warned about this file already this session: a reminder repeats, it does not inform
    elif a.when == "post":
        resp = ev.get("tool_response")
        size = len(json.dumps(resp)) if resp is not None else 0
        if name == "Bash" and isinstance(resp, dict) and "stdout" in resp:
            # Only stdout and stderr reach the model; bashEditDiff and the flags do not (T-20261116-12).
            size = len(str(resp.get("stdout") or "")) + len(str(resp.get("stderr") or ""))
        blocks = resp.get("content") if isinstance(resp, dict) else resp
        if isinstance(blocks, list) and any(isinstance(b, dict) and b.get("type") == "image" for b in blocks):
            # MCP content blocks: an image costs by its pixels, not its base64 (R-20261219-2)
            size = sum(int(IMAGE_TOKENS * CHARS_PER_TOKEN) if b.get("type") == "image" else len(json.dumps(b))
                       for b in blocks if isinstance(b, dict))
        if name == "Read" and ((isinstance(resp, dict) and resp.get("type") == "image")
                               or str(inp.get("file_path") or "").lower().endswith(IMAGE_EXT)):
            size = int(IMAGE_TOKENS * CHARS_PER_TOKEN)   # base64 length is not the image's token cost
        # No "trim at the source" nudge since 0.4.35: it changed nothing measurable (R-20261219-2).
        # A subagent's hooks carry the parent's session_id plus agent_id; its output never reaches
        # the main context, so it stays off the main meter (T-20261116-7).
        note = None if ev.get("agent_id") else meter_add(ev.get("session_id"), name, size)
        if note:
            msg = msg + " " + note if msg else note
    if msg:
        json.dump({"hookSpecificOutput": {"hookEventName": "PreToolUse" if a.when == "pre" else "PostToolUse",
                                          "additionalContext": msg}}, sys.stdout)
    return 0


def nudge_once(ev, fp):
    """True the first time a file is nudged in a session (per subagent); without a session id, always True."""
    session = ev.get("session_id")
    if not session:
        return True
    key = "%s.%s.nudged" % (session, ev.get("agent_id") or "main")
    f = _meter_file(key)
    try:
        seen = set(json.loads(f.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        seen = set()
    fp = os.path.normcase(os.path.abspath(str(fp)))
    if fp in seen:
        return False
    seen.add(fp)
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(sorted(seen)), encoding="utf-8")
    except OSError:
        pass
    return True


def _meter_file(session):
    root = Path(os.environ.get("TOKENWRIGHT_METER_DIR") or Path(__import__("tempfile").gettempdir()) / "tokenwright-meter")
    return root / ("%s.json" % re.sub(r"[^A-Za-z0-9_.-]", "_", str(session)))


def _meter_load(session):
    try:
        return json.loads(_meter_file(session).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"chars": 0, "said": 0, "by_tool": {}}


def meter_add(session, name, size):
    """Add one tool result to the session meter; return a note when it crosses the next step."""
    if not session:
        return None
    m = _meter_load(session)
    m["chars"] += size
    m["by_tool"][name] = m["by_tool"].get(name, 0) + size
    step = tokens(m["chars"]) // METER_STEP_TOKENS
    note = None
    if step > m["said"]:
        m["said"] = step
        top = max(m["by_tool"].items(), key=lambda kv: kv[1])
        note = ("tokenwright meter: ~%dk tokens of tool output so far this session (most from %s, ~%dk). "
                "Every later turn carries it until /compact or /clear." % (
                    tokens(m["chars"]) // 1000, top[0], tokens(top[1]) // 1000))
    try:
        f = _meter_file(session)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(m), encoding="utf-8")
    except OSError:
        pass
    return note


def cmd_meter(a):
    session = a.session
    if not session:
        files = list(_meter_file("x").parent.glob("*.json"))
        if not files:
            out("tw ~0k")
            return 0
        session = max(files, key=lambda p: p.stat().st_mtime).stem
    m = _meter_load(session)
    out("tw ~%dk" % (tokens(m["chars"]) // 1000))
    return 0


def _saved(v):
    if not re.fullmatch(r"\d+(\.\d+)?[kKmM]?", v.strip()):
        raise argparse.ArgumentTypeError("--saved takes a token count such as 12000, 12k or 1.5m, not %r" % v)
    return v.strip()


def cmd_note(a):
    """Nothing to store: the command line itself sits in the transcript, where reports read it."""
    out("noted")
    return 0


# ---------------------------------------------------------------- crush
# harvestwright: alla-headroom https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/advanced_llm_apps/llm_optimization_tools/headroom_context_optimization adopt-partly - 2026-12-03
# Idea (keep first and last items plus anomalies, keep the original retrievable) from Headroom's SmartCrusher and CCR;
# written fresh, no code copied.

_MASK = re.compile(r"0x[0-9a-fA-F]+|\b(?=[0-9a-fA-F]*\d)[0-9a-fA-F]{8,}\b|\d+")
_LEVEL = re.compile(r"\b(TRACE|DEBUG|INFO|NOTICE|WARN(?:ING)?|ERROR|FATAL|CRITICAL|PANIC)\b", re.I)


def _big_array(data):
    if isinstance(data, list):
        return data, None
    if isinstance(data, dict):
        found = []

        def walk(d, path, depth):
            for k, v in d.items():
                if isinstance(v, list):
                    found.append((path + k, v))
                elif isinstance(v, dict) and depth < 3:
                    walk(v, path + k + ".", depth + 1)
        walk(data, "", 0)
        if found:
            k, v = max(found, key=lambda kv: len(kv[1]))
            return v, k
    return None, None


def crush_items(items, head=3, tail=2, rare=0.03):
    """Indexes to keep and the rare field=value pairs that pulled items in."""
    n = len(items)
    keep = set(range(min(head, n))) | set(range(max(0, n - tail), n))
    why = []
    fields = sorted({k for it in items if isinstance(it, dict) for k in it})
    limit = max(1, int(rare * n))
    for f in fields:
        vals = [json.dumps(it.get(f), sort_keys=True) if isinstance(it, dict) else "<item>" for it in items]
        counts = Counter(vals)
        if len(counts) > 10 or len(counts) < 2:
            continue
        for v, c in counts.items():
            if c <= limit:
                keep.update(i for i, x in enumerate(vals) if x == v)
                why.append("%s=%s" % (f, v[:30]))
    return sorted(keep), why


def crush_log(lines):
    """Templates with counts, plus every line whose level is not the most common level."""
    templates = Counter(_MASK.sub("#", ln.strip()) for ln in lines if ln.strip())
    levels = []
    for ln in lines:
        m = _LEVEL.search(ln)
        levels.append(m.group(1).upper() if m else None)
    modal = Counter(lv for lv in levels if lv).most_common(1)
    modal = modal[0][0] if modal else None
    odd = [(i, ln) for i, (ln, lv) in enumerate(zip(lines, levels)) if lv and lv != modal]
    return templates, odd


def _csv_unsafe(v):
    """A string that splits a CSV row or reads as a JSON scalar ("null", "true", "1") keeps the output JSON."""
    if len((v + "x").splitlines()) > 1 or "\r" in v:
        return True
    try:
        json.loads(v)
        return True
    except ValueError:
        return False


def cmd_crush(a):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    try:
        raw = sys.stdin.buffer.read() if a.file in (None, "-") else Path(a.file).read_bytes()
    except OSError as e:
        print("crush: cannot read %s: %s" % (a.file, e.strerror or e), file=sys.stderr)
        return 2
    save_dir = Path(a.save or Path(__import__("tempfile").gettempdir()) / "tokenwright-crush")
    save_dir.mkdir(parents=True, exist_ok=True)
    full = save_dir / ("%s.txt" % hashlib.sha1(raw).hexdigest()[:12])
    full.write_bytes(raw)
    text = raw.decode("utf-8-sig", "replace")
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    items, key = _big_array(data) if data is not None else (None, None)
    if items is not None:
        keep, why = crush_items(items, a.keep_head, a.keep_tail, a.rare)
        rows = [items[i] for i in keep]
        cols = list(rows[0]) if rows and isinstance(rows[0], dict) else None
        # alla-toon: flat uniform rows print as CSV, 17-32% fewer tokens than compact JSON
        # (https://github.com/Shubhamsaboo/awesome-llm-apps/tree/main/advanced_llm_apps/llm_optimization_tools/toonify_token_optimization)
        if not a.json and cols and all(isinstance(r, dict) and list(r) == cols and not any(
                isinstance(v, (dict, list)) or isinstance(v, str) and _csv_unsafe(v)
                or isinstance(v, float) and v - v != 0  # NaN or Infinity would print like the strings "nan"/"inf"
                for v in r.values()) for r in rows) and "i" not in cols and not any(
                _csv_unsafe(c) for c in cols):
            import csv
            import io
            buf = io.StringIO()
            w = csv.writer(buf, lineterminator="\n")
            w.writerow(["i"] + cols)
            for i, r in zip(keep, rows):
                w.writerow([i] + [json.dumps(r[c]) if r[c] is None or isinstance(r[c], bool) else r[c]
                                  for c in cols])
            out(buf.getvalue().rstrip("\n"))
        else:
            kept = [{"i": i, "item": items[i]} for i in keep]
            out(json.dumps(kept if key is None else {key: kept}, separators=(",", ":"), ensure_ascii=False))
        out("crush: kept %d of %d items%s%s, full output at %s" % (
            len(keep), len(items), " (rare: %s)" % ", ".join(why[:8]) if why else "",
            "; only array %s shown, the rest of the object left out" % key if key else "", full))
        return 0
    lines = text.splitlines()
    templates, odd = crush_log(lines)
    for t, c in templates.most_common(a.top):
        out("%6d  %s" % (c, t[:200]))
    if len(templates) > a.top:
        out("   ... %d more templates" % (len(templates) - a.top))
    for i, ln in odd[:50]:
        out("line %d: %s" % (i + 1, ln[:300]))
    if len(odd) > 50:
        out("   ... %d more off-level lines" % (len(odd) - 50))
    out("crush: %d lines, %d templates, %d off-level lines, full output at %s" % (
        len(lines), len(templates), len(odd), full))
    return 0


# harvestwright: ac-chronicle-stats https://github.com/github/awesome-copilot/tree/main/extensions/chronicle-stats tier A 2026-12-03
# Cross-session usage rollup: idea from chronicle-stats and ai-credits-breakdown (github/awesome-copilot, MIT),
# written fresh for Claude Code transcripts.
# List prices in dollars per million tokens: input, output, and the share of the input price that a cache read costs.
# Read 2026-12-22 from https://platform.claude.com/docs/en/about-claude/pricing. Estimates, not a bill. A model that
# is not listed stays unpriced: a guessed price for a new model goes wrong without a sign.
PRICES = {
    "fable-5-2": (8, 40, 0.025), "mythos-5-2": (8, 40, 0.025),
    "fable-5-1": (10, 50, 0.025), "mythos-5-1": (10, 50, 0.025), "fable-5": (10, 50, 0.1), "mythos-5": (10, 50, 0.1),
    "opus-5-6": (4, 20, 0.05), "opus-5-5": (4, 20, 0.05), "opus-5": (5, 25, 0.1), "opus-4-8": (5, 25, 0.1),
    "opus-4-7": (5, 25, 0.1), "opus-4-6": (5, 25, 0.1), "opus-4-5": (5, 25, 0.1), "opus-4-1": (15, 75, 0.1),
    "opus-4": (15, 75, 0.1),
    "sonnet-5-6": (2, 10, 0.05), "sonnet-5-5": (2, 10, 0.05), "sonnet-5": (2, 10, 0.1), "sonnet-4-6": (3, 15, 0.1),
    "sonnet-4-5": (3, 15, 0.1), "sonnet-4": (3, 15, 0.1),
    "haiku-5-5": (0.1, 0.5, 0.1), "haiku-4-5": (1, 5, 0.1),
}
LONG_PROMPT = {"haiku-5-5": (100000, 0.5, 2.5)}     # a prompt over this many tokens: input and output price
FAST_X = 2                  # fast mode doubles both prices on every model that offers it
CACHE_5M_X, CACHE_1H_X = 1.25, 2.0
_MODEL_NAME = re.compile(r"(fable|mythos|opus|sonnet|haiku)-(\d+)(?:-(\d{1,2}))?(?!\d)")
REUSED_SHARE = 0.5          # a call whose input is at least this share cache read reused the prompt cache


def model_key(model):
    """The family and version in a model id, dates and prefixes dropped: claude-opus-4-5-20251101 -> opus-4-5."""
    m = _MODEL_NAME.search((model or "").lower())
    return "-".join(x for x in m.groups() if x) if m else None


def usage_calls(root, since=None, project=None):
    """Yield one dict per billed model call in every transcript under root (subagent files included)."""
    root = Path(root)
    seen = set()
    for f in sorted(root.glob("**/*.jsonl")):
        parts = f.relative_to(root).parts
        proj = parts[0] if len(parts) > 1 else f.stem
        if project and project.lower() not in proj.lower():
            continue
        session = f.parent.parent.name if f.parent.name == "subagents" else f.stem
        try:
            fh = open(f, encoding="utf-8", errors="replace")
        except OSError:
            continue
        first = None
        with fh:
            for line in fh:
                if '"usage"' not in line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                msg = rec.get("message") if isinstance(rec, dict) else None
                if not isinstance(rec, dict) or rec.get("type") != "assistant" or not isinstance(msg, dict) \
                        or not isinstance(msg.get("usage"), dict):
                    continue
                model = msg.get("model") or "?"
                if model == "<synthetic>":
                    continue
                if first is None:   # before the filters below: a resumed file opens with calls counted elsewhere
                    first = sum(int(msg["usage"].get(k) or 0) for k in
                                ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
                req = rec.get("requestId") or msg.get("id")
                if req:
                    if req in seen:     # one response spans several lines that repeat its usage
                        continue
                    seen.add(req)
                day = str(rec.get("timestamp") or "")[:10] or "?"
                if since and day < since:
                    continue
                u = msg["usage"]
                w = int(u.get("cache_creation_input_tokens") or 0)
                cc = u.get("cache_creation") if isinstance(u.get("cache_creation"), dict) else {}
                w1h = min(int(cc.get("ephemeral_1h_input_tokens") or 0), w)
                yield {"day": day, "model": model, "project": proj, "session": session,
                       "fresh": int(u.get("input_tokens") or 0), "out": int(u.get("output_tokens") or 0),
                       "read": int(u.get("cache_read_input_tokens") or 0), "w5m": w - w1h, "w1h": w1h,
                       "fast": u.get("speed") == "fast", "first": first, "thread": str(f),
                       "subagent": f.parent.name == "subagents"}


def call_cost(c):
    key = model_key(c["model"])
    if key not in PRICES:
        return None
    pin, pout, read_x = PRICES[key]
    if key in LONG_PROMPT and c["fresh"] + c["read"] + c["w5m"] + c["w1h"] > LONG_PROMPT[key][0]:
        pin, pout = LONG_PROMPT[key][1:]
    x = FAST_X if c.get("fast") else 1
    return x * (c["fresh"] * pin + c["out"] * pout + c["read"] * pin * read_x
                + c["w5m"] * pin * CACHE_5M_X + c["w1h"] * pin * CACHE_1H_X) / 1e6


def cache_state(c):
    writes = c["w5m"] + c["w1h"]
    if not c["read"] and not writes:
        return "uncached"
    total = c["fresh"] + c["read"] + writes
    return "reused" if c["read"] >= REUSED_SHARE * total else "rebuilt"


def usage_rollup(calls, by):
    rows = defaultdict(Counter)
    for c in calls:
        r = rows[c[by]]
        for k in ("fresh", "out", "read", "w5m", "w1h"):
            r[k] += c[k]
        r["calls"] += 1
        r[cache_state(c)] += 1
        cost = call_cost(c)
        if cost is None:
            r["unpriced"] += 1
        else:
            r["usd_micro"] += int(round(cost * 1e6))
    return rows


def startup_part(c, tokens=None):
    """The call's share of the first request's tokens (or of `tokens` of them), as a call of its own. They stand at the
    front of every request, so they are read from the cache first, then written, then sent fresh; no output is theirs."""
    left = c["first"] if tokens is None else min(tokens, c["first"])
    part = dict(c, out=0)
    for k in ("read", "w1h", "w5m", "fresh"):
        part[k] = min(left, c[k])
        left -= part[k]
    return part


def startup_rollup(calls, by, step=10000):
    """Per row: what the first request of each session (system prompt, tools, skill list, instruction files, first message)
    costs over all of its calls, and what `step` tokens of it cost."""
    rows = {}
    for c in calls:
        cost = call_cost(c)
        r = rows.setdefault("subagents" if c["subagent"] else c[by], {"calls": 0, "unpriced": 0, "usd": 0.0, "startup_usd": 0.0,
                                                                      "step_usd": 0.0, "firsts": {}})
        r["calls"] += 1
        r["firsts"][c["thread"]] = c["first"]
        if cost is None:
            r["unpriced"] += 1
            continue
        # LONG_PROMPT prices depend on the whole prompt, so the part is priced as a share of the call at its own rate.
        whole = call_cost(dict(c, out=0))
        unit = call_units(c)
        r["usd"] += cost
        r["startup_usd"] += whole * call_units(startup_part(c)) / unit if unit else 0
        r["step_usd"] += whole * call_units(startup_part(c, step)) / unit if unit else 0
    return rows


def call_units(c):
    """Input of a call in fresh-token units: a cache read counts its price share, a cache write its surcharge."""
    key = model_key(c["model"])
    read_x = PRICES[key][2] if key in PRICES else 0.1
    return c["fresh"] + c["read"] * read_x + c["w5m"] * CACHE_5M_X + c["w1h"] * CACHE_1H_X


def print_startup(rows, by, top, as_json, since, step=10000):
    import statistics
    out = {}
    for k, r in rows.items():
        firsts = sorted(r.pop("firsts").values())
        out[k] = dict(r, sessions=len(firsts), startup_tokens=int(statistics.median(firsts)),
                      startup_share=round(r["startup_usd"] / r["usd"], 4) if r["usd"] else None)
    order = sorted(out.items(), key=lambda kv: -kv[1]["startup_usd"])
    usd, start, less = (sum(r[k] for r in out.values()) for k in ("usd", "startup_usd", "step_usd"))
    unpriced = sum(r["unpriced"] for r in out.values())
    if as_json:
        print(json.dumps({"since": since, "by": by, "usd": usd, "startup_usd": start, "step_tokens": step, "step_usd": less,
                          "unpriced": unpriced, "rows": dict(order[:top] if top else order)}, indent=1))
        return 0
    print("%-40s %8s %7s %9s %9s %11s %6s" % (by, "sessions", "calls", "startup", "est_usd", "startup_usd", "share"))
    for k, r in order[:top] if top else order:
        print("%-40s %8d %7d %9d %9.2f %11.2f %5s%%" % (str(k)[-40:], r["sessions"], r["calls"], r["startup_tokens"], r["usd"],
              r["startup_usd"], "-" if r["startup_share"] is None else round(100 * r["startup_share"])))
    if usd:
        print("Startup is %.1f%% of $%.2f (estimate at list prices). %d tokens less at the start of every session: $%.2f less (%.1f%%)."
              % (100 * start / usd, usd, step, less, 100 * less / usd))
    else:
        print("no priced calls found")
    if unpriced:
        print("(%d calls on models without a list price are left out of the dollar columns)" % unpriced)
    print("startup = median size of a session's first request, first message included. What is in it: `tw.py catalog startup` and `catalog budget`.")
    return 0


def usage_tips(total, by_model):
    tips = []
    calls = total["calls"] or 1
    if total["rebuilt"] / calls > 0.2:
        tips.append("%d%% of calls rebuilt the prompt cache: pauses past the cache TTL and edits to early "
                    "context re-write the prefix; finish or hand off before a break"
                    % (100 * total["rebuilt"] // calls))
    paid = total["usd_micro"] or 1
    top = sorted(by_model.items(), key=lambda kv: -kv[1]["usd_micro"])[:1]
    for model, r in top:
        if "opus" in str(model).lower() and r["usd_micro"] / paid > 0.7:
            tips.append("%s is %d%% of estimated spend: send searches and mechanical steps to a cheaper "
                        "subagent model" % (model, 100 * r["usd_micro"] // paid))
    ins = total["fresh"] + total["read"] + total["w5m"] + total["w1h"]
    if ins and total["read"] / ins < 0.7:
        tips.append("cache read is only %d%% of input tokens: keep the prompt prefix stable (same CLAUDE.md, "
                    "skills and tools) so later calls reuse it" % (100 * total["read"] // ins))
    return tips


def cmd_usage(a):
    root = Path(a.root) if a.root else Path.home() / ".claude" / "projects"
    if not root.is_dir():
        sys.exit("no transcripts under %s" % root)
    since = a.since
    if a.days and not since:
        import datetime
        since = (datetime.date.today() - datetime.timedelta(days=a.days - 1)).isoformat()
    calls = list(usage_calls(root, since, a.project))
    if a.startup:
        return print_startup(startup_rollup(calls, a.by), a.by, a.top, a.json, since)
    rows = usage_rollup(calls, a.by)
    total = Counter()
    for r in rows.values():
        total.update(r)
    tips = usage_tips(total, rows if a.by == "model" else usage_rollup(calls, "model"))
    if a.by == "day":
        order = sorted(rows.items(), reverse=True)
    else:
        order = sorted(rows.items(), key=lambda kv: (-kv[1]["usd_micro"], -kv[1]["calls"]))
    order = order[:a.top] if a.top else order
    if a.json:
        print(json.dumps({"since": since, "by": a.by, "total": dict(total),
                          "rows": {k: dict(v) for k, v in order}, "tips": tips}, indent=1))
        return 0

    def line(key, r):
        c = r["calls"] or 1
        return "%-28s %7d %10d %9d %12d %10d %9.2f %4d%% %4d%%" % (
            str(key)[-28:], r["calls"], r["fresh"], r["out"], r["read"], r["w5m"] + r["w1h"],
            r["usd_micro"] / 1e6, 100 * r["reused"] // c, 100 * r["rebuilt"] // c)
    print("%-28s %7s %10s %9s %12s %10s %9s %5s %5s" % (a.by, "calls", "fresh_in", "output", "cache_read",
                                                        "cache_wr", "est_usd", "reuse", "rebld"))
    for k, r in order:
        print(line(k, r))
    print(line("TOTAL", total))
    if total["unpriced"]:
        print("(%d calls on models without a list price are left out of est_usd)" % total["unpriced"])
    for t in tips:
        print("tip: " + t)
    return 0


TIDY = Path(__file__).resolve().parent.parent.parent / "tokenwright-catalog" / "scripts" / "tidy.py"


def cmd_catalog(a):
    if not TIDY.is_file():
        print("tokenwright: tidy.py not found at %s" % TIDY, file=sys.stderr)
        return 2
    return __import__("subprocess").run([sys.executable, str(TIDY)] + (a.args or ["--help"])).returncode


# ---------------------------------------------------------------- audit
AUDIT_DESC_TOKENS = 250     # the three skill descriptions, sent with every request (2026-12-17 audit)
CRUSH_KEEP = 0.15           # estimate: crush keeps about this share of a big JSON or log dump
_TW_CALL = re.compile(r"\b(tw|tidy)\.py\b")


def _dump_kind(text):
    s = text.lstrip()
    if s[:1] in "{[":
        return "json"
    lines = text.splitlines()
    return "log" if len(lines) > 200 else "text"


def audit_session(path, parked_tokens=0):
    """One session's tokenwright ledger: what it cost, what it did, and the chances it missed.
    Missed tokens are counted twice: once when the output lands, then 'carried' as cache reads on every later request."""
    uses, reqs, rows = {}, 0, []
    r = {"session": path.stem[:8], "requests": 0, "tw_calls": 0, "tw_output": 0, "hook_text": 0,
         "skill_loads": 0, "note_claims": 0, "big_output": 0, "dumps": 0, "rereads": 0}
    last_read = {}      # path -> request index of the last full Read with no edit since
    for kind, d in load_events(path):
        if kind == "usage":
            reqs += 1
        elif kind == "use":
            uses[d["id"]] = d
            inp = d["input"]
            if d["name"] == "Skill" and "tokenwright" in str(inp.get("skill", "")):
                r["skill_loads"] += 1
            cmd = _cmd(inp)
            if cmd and _TW_CALL.search(cmd):
                r["tw_calls"] += 1
                m = re.search(r"note\b.*--saved[ =](\S+)", cmd)
                if m:
                    v = m.group(1).strip("'\"").lower()
                    mult = 1000 if v.endswith("k") else 1_000_000 if v.endswith("m") else 1
                    try:
                        r["note_claims"] += int(float(v.rstrip("km")) * mult)
                    except ValueError:
                        pass
            if d["name"] in ("Edit", "Write", "NotebookEdit"):
                last_read.pop(_norm_path(inp.get("file_path")), None)
        elif kind == "result":
            u = uses.get(d["id"]) or {}
            t, text = tokens(len(d["text"])), d["text"]
            if "tokenwright:" in text[:4000] and u.get("name") != "Bash":
                r["hook_text"] += tokens(len(text[text.find("tokenwright:"):][:600]))
            cmd = _cmd(u.get("input") or {})
            if cmd and _TW_CALL.search(cmd):
                r["tw_output"] += t
                continue
            inp = u.get("input") or {}
            if u.get("name") == "Read" and not (inp.get("offset") or inp.get("limit")):
                fp = _norm_path(inp.get("file_path"))
                if fp in last_read and t > 500 and not d["error"]:
                    r["rereads"] += t
                    rows.append((reqs, t))
                last_read[fp] = reqs
            elif len(text) >= BIG_OUTPUT_CHARS and u.get("name") not in ("Read", "Agent", "Task"):
                k = _dump_kind(text)
                if k in ("json", "log"):
                    r["dumps"] += t
                    rows.append((reqs, int(t * (1 - CRUSH_KEEP))))
                else:
                    r["big_output"] += t
    r["requests"] = reqs
    r["fixed_cost"] = AUDIT_DESC_TOKENS * reqs
    r["parking_saving"] = parked_tokens * reqs
    r["missed_now"] = sum(t for _, t in rows)
    r["missed_carried"] = sum(t * max(reqs - at, 0) for at, t in rows)
    return r


def _parked_tokens():
    f = Path.home() / ".agents" / "parked-skills" / "PARKED.md"
    try:
        return tokens(len(f.read_text(encoding="utf-8", errors="replace")))
    except OSError:
        return 0


def cmd_audit(a):
    root = Path(a.root) if a.root else Path.home() / ".claude" / "projects"
    files = sorted(root.glob("*/*.jsonl"), key=lambda p: p.stat().st_mtime)[-a.last:]
    parked = _parked_tokens() if a.parked is None else a.parked
    rows = [audit_session(p, parked) for p in files]
    keys = ["requests", "fixed_cost", "parking_saving", "tw_calls", "tw_output", "hook_text", "skill_loads",
            "note_claims", "rereads", "dumps", "big_output", "missed_now", "missed_carried"]
    tot = {k: sum(r[k] for r in rows) for k in keys}
    if a.json:
        print(json.dumps({"sessions": len(rows), "parked_tokens": parked, "total": tot,
                          "rows": rows if a.rows else []}, indent=1))
        return 0
    out("tokenwright audit: %d sessions, %d requests (parked lines ~%d tokens a request)"
        % (len(rows), tot["requests"], parked))
    out("  fixed cost (descriptions)  %10d tokens" % tot["fixed_cost"])
    out("  parking saving             %10d tokens" % tot["parking_saving"])
    out("  runtime: %d tw.py/tidy.py calls, %d tokens out, %d hook tokens, %d skill loads, %d claimed saved"
        % (tot["tw_calls"], tot["tw_output"], tot["hook_text"], tot["skill_loads"], tot["note_claims"]))
    out("  missed: re-reads %d, JSON/log dumps %d, other big output %d (not crushable, not counted)"
        % (tot["rereads"], tot["dumps"], tot["big_output"]))
    out("  a tool would have saved ~%d tokens on arrival, ~%d more carried as cache reads"
        % (tot["missed_now"], tot["missed_carried"]))
    out("  carried tokens bill at the cache-read rate (about a tenth of input)")
    if a.rows:
        for r in rows:
            out("  %s req %5d tw %3d missed %8d carried %10d" % (r["session"], r["requests"], r["tw_calls"],
                                                             r["missed_now"], r["missed_carried"]))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="tw.py", description=__doc__.split("\n")[0])
    p.add_argument("--version", action="version", version=VERSION)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("changed", help="which files changed since the last snapshot; diff only")
    s.add_argument("paths", nargs="+")
    s.add_argument("--snapshots", help="snapshot dir (default .tokenwright/snapshots or $TOKENWRIGHT_SNAPSHOTS)")
    s.add_argument("--context", type=int, default=2, help="diff context lines")
    s.add_argument("--quiet", action="store_true", help="status lines only, no diff")
    s.add_argument("--dry-run", action="store_true", help="compare but do not update the snapshot")
    s.set_defaults(fn=cmd_changed)
    s = sub.add_parser("score", help="rank token sinks in a transcript")
    s.add_argument("transcript", nargs="?", help="JSONL path (default: newest under ~/.claude/projects)")
    s.add_argument("--top", type=int, default=10)
    s.add_argument("--json", action="store_true")
    s.add_argument("--no-subagents", action="store_true", help="score the main transcript only")
    s.add_argument("--compare", type=int, default=0, metavar="N",
                   help="compare with the best of the newest N past sessions in the same project")
    s.add_argument("--window", type=int, default=0, metavar="N",
                   help="replay the session as if it compacted at N context tokens")
    s.add_argument("--summary", type=int, default=None, metavar="N",
                   help="tokens a compaction leaves above the first request, for --window (default %d)" % COMPACT_SUMMARY)
    s.set_defaults(fn=cmd_score)
    s = sub.add_parser("media", help="rank image, audio and big-output tokens across sessions by offload kind")
    s.add_argument("--days", type=int, default=60)
    s.add_argument("--root", help="transcript folder (default ~/.claude/projects)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_media)
    s = sub.add_parser("repeats", help="command sequences repeated across sessions")
    s.add_argument("transcripts", nargs="*")
    s.add_argument("--last", type=int, default=30, help="with no paths, scan the newest N transcripts")
    s.add_argument("--min-len", type=int, default=3)
    s.add_argument("--max-len", type=int, default=6)
    s.add_argument("--min-sessions", type=int, default=3)
    s.add_argument("--top", type=int, default=8)
    s.set_defaults(fn=cmd_repeats)
    s = sub.add_parser("skill", help="token cost of a skill or plugin")
    s.add_argument("dir")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_skill)
    s = sub.add_parser("estimate", help="rough token count of files")
    s.add_argument("paths", nargs="+")
    s.add_argument("--total-only", action="store_true")
    s.set_defaults(fn=cmd_estimate)
    s = sub.add_parser("outline", help="a code file's declarations with first and last line, for a ranged Read")
    s.add_argument("paths", nargs="+")
    s.add_argument("--match", metavar="TEXT", help="only entries whose first line contains TEXT")
    s.set_defaults(fn=cmd_outline)
    s = sub.add_parser("startdocs", help="size the docs every session loads whole; flag ones near the Read spill limit")
    s.add_argument("paths", nargs="*")
    s.add_argument("--root", default=".")
    s.add_argument("--warn", type=int, default=STARTDOC_WARN_TOKENS)
    s.add_argument("--strict", action="store_true", help="exit 1 when any doc is flagged")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_startdocs)
    s = sub.add_parser("catalog", help="skill catalog commands (tidy.py): lint, conflicts, budget, park...")
    s.add_argument("args", nargs=argparse.REMAINDER)
    s.set_defaults(fn=cmd_catalog)
    s = sub.add_parser("hook", help="hook entry point (stdin JSON)")
    s.add_argument("when", choices=("pre", "post"))
    s.set_defaults(fn=cmd_hook)
    s = sub.add_parser("meter", help="tool output so far in a session, counted by the hook")
    s.add_argument("session", nargs="?", help="session id (default: the most recent)")
    s.set_defaults(fn=cmd_meter)
    s = sub.add_parser("note", help="record why/how tokenwright was used and the tokens you think it saved")
    s.add_argument("--saved", default="0", type=_saved, help="estimated tokens saved, e.g. 12000 or 12k")
    s.add_argument("--why", default="")
    s.add_argument("--how", default="")
    s.set_defaults(fn=cmd_note)
    s = sub.add_parser("usage", help="roll up all transcripts by day, model, project or session")
    s.add_argument("--root", help="transcript folder (default ~/.claude/projects)")
    s.add_argument("--by", choices=("day", "model", "project", "session"), default="day")
    s.add_argument("--days", type=int, default=0, help="only the last N days")
    s.add_argument("--since", help="only calls on or after YYYY-MM-DD")
    s.add_argument("--project", help="only project folders whose name contains this")
    s.add_argument("--top", type=int, default=0, help="print at most N rows")
    s.add_argument("--startup", action="store_true", help="what the startup context costs over all calls, and what 10,000 tokens less would save")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_usage)
    s = sub.add_parser("audit", help="did tokenwright pay across the last N sessions: cost, use, missed chances")
    s.add_argument("--last", type=int, default=50)
    s.add_argument("--root", help="transcript folder (default ~/.claude/projects)")
    s.add_argument("--parked", type=int, help="parked-line tokens kept out of each request (default: size PARKED.md)")
    s.add_argument("--rows", action="store_true", help="one line per session")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_audit)
    s = sub.add_parser("results", help="tool output per request by model and effort: growth, lines asked, a lower limit")
    s.add_argument("--days", type=int, default=30, help="only the last N days (0: all; default 30)")
    s.add_argument("--by", choices=("model", "version"), default="model",
                   help="version: also split by the version of Claude Code")
    s.add_argument("--limit", type=int, default=INLINE_LIMIT, metavar="CHARS",
                   help="inline limit for the kept-out column (default %d)" % INLINE_LIMIT)
    s.add_argument("--top", type=int, default=15, help="print at most N groups")
    s.add_argument("--root", help="transcript folder (default ~/.claude/projects)")
    s.add_argument("--json", action="store_true")
    s.set_defaults(fn=cmd_results)
    s = sub.add_parser("crush", help="triage view of big JSON/log output; full copy saved to disk")
    s.add_argument("file", nargs="?", help="file to read (default stdin)")
    s.add_argument("--keep-head", type=int, default=3)
    s.add_argument("--keep-tail", type=int, default=2)
    s.add_argument("--rare", type=float, default=0.03, help="a field value in at most this share of items is kept")
    s.add_argument("--top", type=int, default=20, help="log templates to print")
    s.add_argument("--save", help="folder for the full copy (default: temp/tokenwright-crush)")
    s.add_argument("--json", action="store_true", help="JSON view even when the kept items fit a CSV table")
    s.set_defaults(fn=cmd_crush)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    try:
        code = main()
        to_stdout(sys.stdout.flush)
    except ReaderGone:
        os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
        code = 0
    sys.exit(code)
