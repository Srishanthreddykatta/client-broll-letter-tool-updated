"""Rebuild output/june md, html, and docx from existing markdown (no Claude)."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(__file__))

from app import get_logo_base64
from brief_document import build_production_brief

ROOT = Path(__file__).parent
OUT = ROOT / "output" / "june"


def _meta_from_html(html_path: Path) -> tuple[str, str]:
    html = html_path.read_text(encoding="utf-8")
    m = re.search(r'<p class="subtitle">(.+?) - (.+?)</p>', html)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    m = re.search(r"<title>(.+?) - Post-Edit", html, re.I)
    if m:
        return m.group(1).strip(), "Episode"
    stem = html_path.stem.replace("_BRoll_Brief_v2", "").replace("_", " ")
    return stem, "Episode"


def main() -> int:
    md_files = sorted(
        p for p in OUT.glob("*_BRoll_Brief_v2.md") if not p.name.startswith("~$")
    )
    if not md_files:
        print(f"No markdown files in {OUT}")
        return 1

    print(f"Rebuilding {len(md_files)} June briefs...\n")
    for i, md_path in enumerate(md_files, 1):
        html_path = md_path.with_suffix(".html")
        docx_path = md_path.with_suffix(".docx")
        if not html_path.is_file():
            print(f"{i}. SKIP {md_path.name} (no html)")
            continue

        client, episode = _meta_from_html(html_path)
        raw_md = md_path.read_text(encoding="utf-8")
        clean_md, html = build_production_brief(
            raw_md, client, episode, logo_b64=get_logo_base64()
        )
        md_path.write_text(clean_md, encoding="utf-8")
        html_path.write_text(html, encoding="utf-8")
        print(f"{i}. {client} — md/html updated", flush=True)

        if i < len(md_files):
            time.sleep(2)
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "html_to_docx.py"),
                str(html_path),
                "-o",
                str(docx_path),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        if result.returncode == 0 and docx_path.is_file():
            print(f"   DOCX ({docx_path.stat().st_size // 1024} KB)", flush=True)
        else:
            tail = (result.stdout + result.stderr).strip().splitlines()
            print(f"   DOCX FAILED: {tail[-1] if tail else 'unknown'}", flush=True)

    print(f"\nDone. Output: {OUT.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
