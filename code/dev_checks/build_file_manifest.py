"""Build or check docs/FILE_MANIFEST.json and docs/FILE_MANIFEST.md.

Hashes are taken from the git index (the bytes that a clean checkout writes,
i.e. after .gitattributes line-ending normalisation), not from the working
tree, so a Windows/CRLF working copy cannot produce hashes that disagree with
the committed files.  The two manifest files are excluded (self-reference).

  python -B code/dev_checks/build_file_manifest.py --write   # after `git add`
  python -B code/dev_checks/build_file_manifest.py --check   # in a clean clone
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SELF = ("docs/FILE_MANIFEST.json", "docs/FILE_MANIFEST.md")


def git(*args: str, binary: bool = False):
    out = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True)
    return out.stdout if binary else out.stdout.decode("utf-8")


def index_files() -> list[dict]:
    rows = []
    for line in git("ls-files", "-s", "-z").split("\0"):
        if not line:
            continue
        meta, path = line.split("\t", 1)
        if path in SELF:
            continue
        blob = meta.split()[1]
        data = git("cat-file", "blob", blob, binary=True)
        rows.append({"path": path, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                     "top_dir": path.split("/", 1)[0] if "/" in path else "(root)"})
    return sorted(rows, key=lambda r: r["path"])


def build(rows: list[dict]) -> tuple[dict, str]:
    summary: dict[str, dict[str, int]] = {}
    for r in rows:
        s = summary.setdefault(r["top_dir"], {"files": 0, "bytes": 0})
        s["files"] += 1
        s["bytes"] += r["bytes"]
    summary = dict(sorted(summary.items(), key=lambda kv: (kv[0] != "(root)", kv[0])))
    total = sum(r["bytes"] for r in rows)
    js = {"repository": "CAPTW/boilerlens", "total_files_excluding_self_manifest": len(rows),
          "total_bytes_excluding_self_manifest": total, "summary_by_top_level": summary, "files": rows}
    md = ["# File manifest", "",
          "[Home](../README.md) · [Documentation](README.md) · [Machine-readable inventory](FILE_MANIFEST.json)", "",
          "This inventory records the paths, byte sizes, and SHA-256 hashes of the files in this repository revision. "
          "The two manifest files are excluded to avoid self-reference. Hashes are computed from the committed bytes "
          "(after the line-ending normalisation in `.gitattributes`), so they match a clean checkout on any platform.", "",
          "| Inventory | Value |", "|---|---:|", f"| Indexed files | {len(rows)} |", f"| Total indexed size | {total:,} bytes |", "",
          "Use the [JSON inventory](FILE_MANIFEST.json) for automated comparisons. A matching hash establishes file identity; "
          "it does not establish the validity of a scientific result. Regenerate with "
          "`python -B code/dev_checks/build_file_manifest.py --write` and verify a clean clone with `--check`.", "",
          "## Directory summary", "", "| Directory | Files | Bytes |", "|---|---:|---:|"]
    md += [f"| `{k}` | {v['files']} | {v['bytes']:,} |" for k, v in summary.items()]
    md += ["", "## File identities", "",
           "Expand a directory to inspect its complete inventory. Hashes describe the current revision, not every historical release.", ""]
    for k, v in summary.items():
        md += ["<details>", f"<summary>{k} — {v['files']} files</summary>", "", "| Path | Bytes | SHA-256 |", "|---|---:|---|"]
        md += [f"| `{r['path']}` | {r['bytes']:,} | `{r['sha256']}` |" for r in rows if r["top_dir"] == k]
        md += ["", "</details>", ""]
    return js, "\n".join(md).rstrip("\n") + "\n"


def check() -> int:
    js = json.loads((ROOT / SELF[0]).read_text(encoding="utf-8"))
    tracked = sorted(p for p in git("ls-files", "-z").split("\0") if p and p not in SELF)
    listed = [r["path"] for r in js["files"]]
    errors = []
    if listed != tracked:
        errors.append(f"file set differs: only in manifest {sorted(set(listed) - set(tracked))}, "
                      f"only in repository {sorted(set(tracked) - set(listed))}")
    for r in js["files"]:
        p = ROOT / r["path"]
        if not p.is_file():
            errors.append(f"{r['path']}: missing in working tree")
            continue
        data = p.read_bytes()
        if len(data) != r["bytes"] or hashlib.sha256(data).hexdigest() != r["sha256"]:
            errors.append(f"{r['path']}: working tree {len(data)} bytes differs from manifest {r['bytes']} bytes or hash")
    _, md = build(js["files"])
    if (ROOT / SELF[1]).read_text(encoding="utf-8") != md:
        errors.append("FILE_MANIFEST.md is not the rendering of FILE_MANIFEST.json")
    print(json.dumps({"files_checked": len(js["files"]), "errors": errors}, indent=2))
    return 1 if errors else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        return check()
    js, md = build(index_files())
    (ROOT / SELF[0]).write_text(json.dumps(js, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    (ROOT / SELF[1]).write_text(md, encoding="utf-8", newline="\n")
    print(f"wrote manifest: {js['total_files_excluding_self_manifest']} files, {js['total_bytes_excluding_self_manifest']} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
