"""Build dist/tokenwright-<version>.zip for upload to Claude Desktop / claude.ai.

The archive root holds .claude-plugin/plugin.json, skills/ and hooks/ directly
(no wrapping folder, unlike GitHub's source zip). Stdlib only.
Usage: python scripts/pack.py
"""
import json, pathlib, sys, zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
INCLUDE = [".claude-plugin", "skills", "hooks", "README.md", "LICENSE"]
SKIP_DIRS = {"__pycache__", "evals", "results"}


def main() -> int:
    manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    desc = manifest.get("description", "")
    if len(desc) > 500:
        print(f"description is {len(desc)} chars; Claude Desktop allows 500", file=sys.stderr)
        return 1
    out = ROOT / "dist" / f"tokenwright-{manifest['version']}.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in INCLUDE:
            p = ROOT / name
            files = [p] if p.is_file() else sorted(f for f in p.rglob("*") if f.is_file())
            for f in files:
                rel = f.relative_to(ROOT)
                if SKIP_DIRS & set(rel.parts[:-1]) or f.suffix == ".pyc":
                    continue
                z.write(f, rel.as_posix())
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
    assert ".claude-plugin/plugin.json" in names
    print(f"{out}  ({len(names)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
