"""Export all output/june HTML briefs to DOCX (skips existing valid files)."""

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "output" / "june"
MIN_DOCX_BYTES = 10_000


def main() -> int:
    html_files = sorted(
        p for p in OUT.glob("*_BRoll_Brief_v2.html") if not p.name.startswith("~$")
    )
    pending = [
        p
        for p in html_files
        if not p.with_suffix(".docx").is_file()
        or p.with_suffix(".docx").stat().st_size < MIN_DOCX_BYTES
    ]

    if not pending:
        print(f"All {len(html_files)} DOCX files already exist in {OUT}")
        return 0

    print(f"Converting {len(pending)} of {len(html_files)} briefs...\n")
    ok = 0
    for i, html_path in enumerate(pending, 1):
        docx_path = html_path.with_suffix(".docx")
        print(f"{i}. {html_path.stem}...", flush=True)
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
            print(f"   OK ({docx_path.stat().st_size // 1024} KB)", flush=True)
            ok += 1
        else:
            tail = (result.stdout + result.stderr).strip().splitlines()
            print(f"   FAILED: {tail[-1] if tail else 'unknown error'}", flush=True)
        time.sleep(4)

    print(f"\nDone: {ok}/{len(pending)} in {OUT.resolve()}")
    return 0 if ok == len(pending) else 1


if __name__ == "__main__":
    raise SystemExit(main())
