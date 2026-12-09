#!/usr/bin/env python3
import json
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
COUNTRIES_JSON = ROOT / "countries.json"
ASSIGNMENT_JSON = ROOT / "rarity_assignment.json"
FLAGS_DIR = ROOT / "flags"

# Default rarity for downloads unless an assignment file exists
DEFAULT_RARITY = "common"
RARITIES = ("common", "rare", "epic", "legendary")


def load_rarity_assignment() -> dict[str, str]:
    """Load code -> rarity mapping from rarity_assignment.json if present."""
    if not ASSIGNMENT_JSON.exists():
        return {}
    try:
        data = json.loads(ASSIGNMENT_JSON.read_text(encoding="utf-8"))
        out: dict[str, str] = {}
        for item in data.get("assignments", []):
            code = (item.get("code") or "").strip().lower()
            rarity = (item.get("rarity") or "").strip().lower()
            if code and rarity in RARITIES:
                out[code] = rarity
        return out
    except Exception as e:
        print(f"[warn] could not read {ASSIGNMENT_JSON}: {e}", file=sys.stderr)
        return {}


def download_one(code: str, rarity: str, timeout: int = 30) -> bool:
    url = f"https://flagpedia.net/data/flags/w1160/{code}.webp"
    out_dir = FLAGS_DIR / rarity
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{code}.webp"

    # Avoid re-downloading if it already exists in the target folder
    if out_path.exists() and out_path.stat().st_size > 0:
        return True

    req = Request(url, headers={"User-Agent": "flagbrary-downloader/1.0"})
    try:
        with urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        out_path.write_bytes(data)
        return True
    except Exception as e:
        print(f"[skip] {code}: {e}", file=sys.stderr)
        return False


def main() -> int:
    if not COUNTRIES_JSON.exists():
        print(f"Missing {COUNTRIES_JSON}", file=sys.stderr)
        return 1

    countries = json.loads(COUNTRIES_JSON.read_text(encoding="utf-8"))
    assignment = load_rarity_assignment()
    if assignment:
        print(f"Loaded rarity assignments for {len(assignment)} countries from {ASSIGNMENT_JSON.name}")
    else:
        print(f"No rarity assignment found at {ASSIGNMENT_JSON.name}; using DEFAULT_RARITY={DEFAULT_RARITY}")

    ok = 0
    fail = 0

    for i, entry in enumerate(countries):
        code = (entry.get("code") or "").strip().lower()
        if not code:
            continue
        rarity = assignment.get(code, DEFAULT_RARITY)
        if rarity not in RARITIES:
            rarity = "common"

        if download_one(code, rarity):
            ok += 1
        else:
            fail += 1

        # Be polite to the CDN
        if (i + 1) % 20 == 0:
            time.sleep(0.2)

    print(f"done: ok={ok} fail={fail}")
    return 0 if fail == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
