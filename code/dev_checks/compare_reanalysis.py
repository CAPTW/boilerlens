"""Compare a re-analysis directory with the published analysis of a reconstructed run.

    python -B code/dev_checks/compare_reanalysis.py <reanalysis_dir> [<published_dir>]

Tables (CSV, JSON), SUMMARY_KO.md and PNG figures are compared byte for byte.  SVG figures are
compared after removing the creation date and the identifiers that matplotlib generates at
random for clip paths and markers, which carry no result.  Prints one line per file and exits
with 1 when any file differs or is missing.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / "results_reconstructed" / "recon24_20261213" / "analysis"
_SVG_VOLATILE = [(re.compile(rb"<dc:date>[^<]*</dc:date>"), b""), (re.compile(rb"\b[pm][0-9a-f]{10}\b"), b"ID")]


def _svg(b: bytes) -> bytes:
    for pat, rep in _SVG_VOLATILE:
        b = pat.sub(rep, b)
    return b


def compare(new: Path, old: Path) -> list[tuple[str, str]]:
    out = []
    for f in sorted(p.name for p in old.iterdir() if p.is_file()):
        a, b = new / f, old / f
        if not a.is_file():
            out.append((f, "missing in the re-analysis"))
        elif a.read_bytes() == b.read_bytes():
            out.append((f, "identical"))
        elif f.endswith(".svg") and _svg(a.read_bytes()) == _svg(b.read_bytes()):
            out.append((f, "identical apart from creation date and generated ids"))
        else:
            out.append((f, "DIFFERS"))
    for f in sorted(p.name for p in new.iterdir() if p.is_file() and not (old / p.name).exists()):
        out.append((f, "only in the re-analysis"))
    return out


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(argv) >= 2 else 2
    new = Path(argv[1])
    old = Path(argv[2]) if len(argv) > 2 else DEFAULT
    res = compare(new, old)
    for f, s in res:
        print(f"{f}: {s}")
    return 0 if all(s.startswith("identical") for _, s in res) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
