"""Agreement test: does a local judge's take pick match the owner's own pick?

Joins answered askwright `compare` questions with the artwright pairwise
judgement made on the same pair (judgements/<key>/judged.json, written by
artwright-judge with a local VLM, both orders). Prints counts only, so the
output can go in the repository; picks and file names stay on disk.

Usage: python scripts/take_agreement.py REVIEW_DIR [REVIEW_DIR ...] [--json OUT]
A REVIEW_DIR holds questions.json + answers.json; judgements are looked up
from each question's media path (".../judgements/<key>/...").
"""
import argparse
import json
import os
import re
import sys
from collections import Counter


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def judge_pick(judged, sides):
    """Map the judge's resolved winner to an option id, 'tie' or 'split'."""
    # resolved.status is "decided" (winner a/b in the judge's own item order)
    # or "tie", which also covers the two orders disagreeing.
    r = judged.get("resolved", {}).get("resolved", {})
    if r.get("status") != "decided" or not r.get("winner"):
        return "tie"
    top = os.path.basename(judged["ranking"]["ranking"][0]["file"])
    opts = [v for k, v in sides.items() if k != "randomized"]
    hits = [o for o in opts if re.search(r"(^|[-_])" + re.escape(o) + r"([-_]|$)", top)]
    return hits[0] if len(hits) == 1 else "unknown"


_INDEX = {}


def by_files(root, d, src, models):
    """Find the judgement whose two files are the ones this question shows.

    The question's files come from the sheet's <stem>.map.json (written next
    to the contact sheet), keeping only files named for the two models.
    """
    mp = os.path.join(d, os.path.splitext(src)[0] + ".map.json")
    if not os.path.exists(mp):
        return None
    mj = load(mp)
    files = list((mj.get("originals") or {}).values()) or \
        [v["file"] for v in (mj.get("map") or {}).values()]
    files = [f for f in files if any(re.search(r"(^|[-_])" + re.escape(o) + r"([-_]|$)",
                                               os.path.basename(f)) for o in models)
             and not (os.path.basename(f).startswith("qwen") and "qwen" not in models)]
    if len(files) != 2:
        return None
    if root not in _INDEX:
        idx = {}
        jd = os.path.join(root, "judgements")
        for k in os.listdir(jd) if os.path.isdir(jd) else []:
            p = os.path.join(jd, k, "judged.json")
            if os.path.exists(p):
                rk = load(p).get("ranking")
                rk = rk.get("ranking") if isinstance(rk, dict) else None
                if rk:  # pairwise judgements only; three-way runs are skipped
                    idx[frozenset(os.path.normcase(r["file"]) for r in rk)] = p
        _INDEX[root] = idx
    return _INDEX[root].get(frozenset(os.path.normcase(f) for f in files))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--json")
    a = ap.parse_args()
    rows = []
    seen = set()  # a pair asked twice (re-asked sets) counts once
    for d in a.dirs:
        Q = load(os.path.join(d, "questions.json"))
        A = load(os.path.join(d, "answers.json"))["answers"]
        root = (Q.get("media_roots") or [d])[0]
        root = root if os.path.isabs(root) else os.path.join(d, root)
        for q in Q["questions"]:
            if q.get("kind") != "compare":
                continue
            ans = A.get(q["id"])
            if not ans or ans.get("state") != "answered" or ans.get("stale"):
                continue
            src = (q.get("media") or [{}])[0].get("src", "")
            sides = q.get("sides", {})
            models = {v for k, v in sides.items() if k != "randomized"}
            m = re.search(r"judgements[\\/]([^\\/]+)", src)
            jp = os.path.join(root, "judgements", m.group(1), "judged.json") if m else None
            if not jp or not os.path.exists(jp):
                jp = by_files(root, d, src, models)
            if not jp or os.path.normcase(jp) in seen:
                continue
            seen.add(os.path.normcase(jp))
            owner = ans.get("choice")
            jp_pick = judge_pick(load(jp), sides)
            rows.append({"set": os.path.basename(d), "q": q["id"],
                         "owner": owner,
                         "owner_decisive": owner in models,
                         "judge": jp_pick, "judge_decisive": jp_pick in models})
    c = Counter()
    for r in rows:
        if r["owner_decisive"] and r["judge_decisive"]:
            c["both_decisive"] += 1
            c["agree" if r["owner"] == r["judge"] else "disagree"] += 1
        elif r["owner_decisive"]:
            c["owner_picked_judge_abstained"] += 1
        elif r["judge_decisive"]:
            c["owner_both_or_neither_judge_picked"] += 1
        else:
            c["neither_decisive"] += 1
    owner_kinds = Counter(r["owner"] if not r["owner_decisive"] else "picked_one" for r in rows)
    judge_kinds = Counter(r["judge"] if not r["judge_decisive"] else "picked_one" for r in rows)
    out = {"pairs": len(rows), "outcomes": dict(c),
           "owner": dict(owner_kinds), "judge": dict(judge_kinds)}
    print(json.dumps(out, indent=1))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"summary": out, "rows": rows}, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
