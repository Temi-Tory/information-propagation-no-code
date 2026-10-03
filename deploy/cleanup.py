#!/usr/bin/env python3
"""Delete visitor uploads older than 24 h; never touch preloaded (protected) examples.

    python3 cleanup.py /opt/infoprop/app/server/temp_uploads [--hours 24] [--dry-run]

Run hourly by infoprop-cleanup.timer. Standard library only.
"""
import json
import shutil
import sys
import time
from pathlib import Path


def main():
    root = Path(sys.argv[1])
    hours = float(sys.argv[sys.argv.index("--hours") + 1]) if "--hours" in sys.argv else 24.0
    dry = "--dry-run" in sys.argv
    cutoff = time.time() - hours * 3600
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        meta = d / "session.json"
        try:
            protected = json.loads(meta.read_text(encoding="utf-8")).get("protected") is True
        except (OSError, ValueError):
            protected = False
        if protected or d.stat().st_mtime > cutoff:
            continue
        print(("would remove " if dry else "removing ") + d.name)
        if not dry:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
