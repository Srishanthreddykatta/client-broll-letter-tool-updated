"""Fast concurrent batch: input/june -> output/june (md, html, docx)."""

from __future__ import annotations

import os
import re
import sys
import time
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(__file__))

import app as _app

_app.CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-6")

from app import (
    parse_file,
    build_prompt_text,
    call_claude_with_text,
    _extract_episode_title_from_cut_sheet,
    get_logo_base64,
)
from brief_document import build_production_brief

BASE = os.path.dirname(__file__)
INPUT_DIR = os.path.join(BASE, "input", "june")
OUTPUT_DIR = os.path.join(BASE, "output", "june")
MAX_WORKERS = 5


def _name_from_filename(filename: str) -> str:
    stem = os.path.splitext(filename)[0]
    stem = re.sub(r"_cut_sheet$", "", stem, flags=re.I)
    stem = re.sub(r"\s*-\s*(Standard|VIP|Unknown Duration).*", "", stem, flags=re.I)
    stem = stem.replace("_", " ").strip()
    return re.sub(r"\s+", " ", stem)


def _safe_stem(name: str) -> str:
    return re.sub(r"[^\w\s-]", "", name).strip().replace(" ", "_")


def _generate_one(filename: str) -> dict:
    filepath = os.path.join(INPUT_DIR, filename)
    t0 = time.time()
    try:
        with open(filepath, "rb") as fh:
            data = fh.read()
        cut_sheet_text = parse_file(data, filename)
        prompt = build_prompt_text(
            "[Extract from cut sheet]",
            "[Extract from cut sheet]",
            "[Extract from cut sheet]",
            "[Extract from cut sheet]",
            "TBD",
            "None provided.",
        )
        brief_md = call_claude_with_text(prompt, cut_sheet_text)
        client_name = _name_from_filename(filename)
        episode_title = _extract_episode_title_from_cut_sheet(cut_sheet_text) or "Episode"
        clean_md, html = build_production_brief(
            brief_md, client_name, episode_title, logo_b64=get_logo_base64()
        )
        stem = _safe_stem(client_name)
        md_path = os.path.join(OUTPUT_DIR, f"{stem}_BRoll_Brief_v2.md")
        html_path = os.path.join(OUTPUT_DIR, f"{stem}_BRoll_Brief_v2.html")
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(clean_md)
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        elapsed = time.time() - t0
        print(f"  OK  {filename} -> {stem} ({elapsed:.0f}s)", flush=True)
        return {
            "ok": True,
            "file": filename,
            "client": client_name,
            "stem": stem,
            "html_path": html_path,
            "md_path": md_path,
        }
    except Exception as exc:
        print(f"  FAIL {filename}: {exc}", flush=True)
        return {"ok": False, "file": filename, "error": str(exc)}


def _export_docx(html_path: str, md_path: str, docx_path: str) -> bool:
    r = subprocess.run(
        [
            sys.executable,
            os.path.join(BASE, "html_to_docx.py"),
            html_path,
            "-o",
            docx_path,
            "--brief-md",
            md_path,
        ],
        capture_output=True,
        text=True,
    )
    return r.returncode == 0 and os.path.isfile(docx_path)


def main() -> int:
    if not os.path.isdir(INPUT_DIR):
        print(f"Missing {INPUT_DIR}")
        return 1

    files = sorted(
        f
        for f in os.listdir(INPUT_DIR)
        if f.lower().endswith((".xlsx", ".xls", ".txt", ".pdf"))
    )
    if not files:
        print(f"No cut sheets in {INPUT_DIR}")
        return 1

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print(f"June batch: {len(files)} files -> {OUTPUT_DIR}")
    print(f"Claude workers: {MAX_WORKERS}\n")

    start = time.time()
    results: list[dict] = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(_generate_one, f): f for f in files}
        for fut in as_completed(futures):
            results.append(fut.result())

    gen_elapsed = time.time() - start
    ok = [r for r in results if r.get("ok")]
    print(f"\nGenerated {len(ok)}/{len(files)} briefs in {gen_elapsed:.0f}s")

    print("\nDOCX export (Word COM, sequential)...")
    docx_ok = 0
    for r in ok:
        docx_path = os.path.join(OUTPUT_DIR, f"{r['stem']}_BRoll_Brief_v2.docx")
        if _export_docx(r["html_path"], r["md_path"], docx_path):
            docx_ok += 1
            print(f"  DOCX {r['stem']}", flush=True)
        else:
            alt = docx_path.replace(".docx", "_word.docx")
            if os.path.isfile(alt):
                docx_ok += 1
                print(f"  DOCX {r['stem']} (as _word.docx)", flush=True)
            else:
                print(f"  DOCX FAILED {r['stem']}", flush=True)

    total = time.time() - start
    print(f"\nDone in {total:.0f}s — {len(ok)} md/html, {docx_ok} docx")
    print(f"Output: {OUTPUT_DIR}")
    for r in results:
        if not r.get("ok"):
            print(f"  FAILED: {r['file']} — {r.get('error')}")
    return 0 if len(ok) == len(files) else 1


if __name__ == "__main__":
    raise SystemExit(main())
